//! The same noise as houdini_dll/noise.blood, line by line, to compare the speed with.
//!
//!     rustc --edition 2021 -O -C target-cpu=x86-64-v3 -C overflow-checks=yes --crate-type cdylib noise.rs -o rust_noise.dll
//!
//! That is the same kind of processor as Blood builds for, with the same checks.

// With plain `if`s Rust makes the processor guess, and on scattered points that takes three times as long. Blood's
// compiler avoids the guessing by itself.
use std::hint::select_unpredictable as pick;
use std::sync::Mutex;

type Vec3 = [f32; 3];
const TOO_FAR: f32 = 8_388_608.0;
const CHUNK: usize = 4096;

fn hash(x: i32, y: i32, z: i32, seed: u32) -> u32 {
    let mut h = seed
        ^ (x as u32).wrapping_mul(0x8da6b343)
        ^ (y as u32).wrapping_mul(0xd8163841)
        ^ (z as u32).wrapping_mul(0xcb1ab31f);
    h = (h ^ (h >> 15)).wrapping_mul(0x2c1b3c6d);
    h = (h ^ (h >> 12)).wrapping_mul(0x297a2d39);
    h ^ (h >> 15)
}

fn slope(h: u32, x: f32, y: f32, z: f32) -> f32 {
    let k = h & 15;
    let u = pick(k < 8, x, y);
    let v = pick(k < 4, y, pick(k == 12 || k == 14, x, z));
    pick(k & 1 == 0, u, -u) + pick(k & 2 == 0, v, -v)
}

fn fade(t: f32) -> f32 { t * t * t * (t * (t * 6.0 - 15.0) + 10.0) }
fn mix(a: f32, b: f32, t: f32) -> f32 { a + t * (b - a) }
fn mix3(a: Vec3, b: Vec3, t: f32) -> Vec3 { [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)] }

fn noise(x: f32, y: f32, z: f32, seed: u32) -> Vec3 {
    if !(x.abs() < TOO_FAR && y.abs() < TOO_FAR && z.abs() < TOO_FAR) { return [0.0; 3]; }
    let (fx, fy, fz) = (x.floor(), y.floor(), z.floor());
    let (ix, iy, iz) = (fx as i32, fy as i32, fz as i32);
    let (dx, dy, dz) = (x - fx, y - fy, z - fz);
    let corner = |i: i32, j: i32, k: i32| -> Vec3 {
        let h = hash(ix + i, iy + j, iz + k, seed);
        let (cx, cy, cz) = (dx - i as f32, dy - j as f32, dz - k as f32);
        [slope(h, cx, cy, cz), slope(h >> 4, cx, cy, cz), slope(h >> 8, cx, cy, cz)]
    };
    let (u, v, w) = (fade(dx), fade(dy), fade(dz));
    let near = mix3(mix3(corner(0, 0, 0), corner(1, 0, 0), u), mix3(corner(0, 1, 0), corner(1, 1, 0), u), v);
    let far = mix3(mix3(corner(0, 0, 1), corner(1, 0, 1), u), mix3(corner(0, 1, 1), corner(1, 1, 1), u), v);
    mix3(near, far, w)
}

fn displace(points: &mut [f32], amplitude: f32, frequency: f32, octaves: u32, seed: u32) {
    for i in 0..points.len() / 3 {
        let (x, y, z) = (points[i * 3], points[i * 3 + 1], points[i * 3 + 2]);
        let mut sum: Vec3 = [0.0; 3];
        let (mut f, mut strength) = (frequency, amplitude);
        for octave in 0..octaves {
            let n = noise(x * f, y * f, z * f, seed.wrapping_add(octave));
            sum = [sum[0] + n[0] * strength, sum[1] + n[1] * strength, sum[2] + n[2] * strength];
            f *= 2.0;
            strength *= 0.5;
        }
        points[i * 3] = x + sum[0];
        points[i * 3 + 1] = y + sum[1];
        points[i * 3 + 2] = z + sum[2];
    }
}

/// # Safety
/// `points` must be valid for `len` floats, with nobody else using them.
#[no_mangle]
pub unsafe extern "C" fn rust_noise_displace(
    points: *mut f32, len: usize, amplitude: f32, frequency: f32, octaves: u32, seed: u32, all_cores: bool,
) -> i32 {
    let points = unsafe { std::slice::from_raw_parts_mut(points, len) };
    if !all_cores {
        displace(points, amplitude, frequency, octaves, seed);
        return 1;
    }
    let chunks = Mutex::new(points.chunks_mut(CHUNK * 3));
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(1, |n| n.get()) {
            s.spawn(|| loop {
                let Some(chunk) = chunks.lock().unwrap().next() else { break };
                displace(chunk, amplitude, frequency, octaves, seed);
            });
        }
    });
    1
}
