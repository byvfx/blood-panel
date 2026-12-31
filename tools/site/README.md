# Docs site

A small static site, built from the guides in `docs`, the notes in `IDEAS.md` and real output of the tools.

```powershell
pip install markdown==3.4.1
python tools/site/build_site.py          # writes _site, and fails on a broken link between its pages
python -m http.server --directory _site  # look at it on http://localhost:8000
```

- `capture.py` runs the eight programs on planted samples and saves what they print in `specimens.json`. Run
  `python tools/site/capture.py dist` after you change a tool's output or help. CI fails if you forget.
- `build_site.py` makes the pages. The text of the home page and the list of tools are in it.
- `static` holds the styles, the script for the test tubes and the "break it yourself" toy, and the
  [IBM Plex](static/fonts/OFL.txt) fonts.

To publish, run this in Git Bash. It builds the site from what is committed and replaces the `gh-pages` branch on GitHub:

```sh
bash tools/site/publish.sh
```

The first time, also set the source under Settings > Pages of the GitHub repo to the `gh-pages` branch.
