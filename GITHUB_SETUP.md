# Putting this project on GitHub (website included)

1. On github.com click **New repository**. Name it, for example, `twin-engine-fighter`. Leave it empty (no README, no licence yet). Create it.
2. Unzip all four zip files into **one** folder (the same folder). You get `src/`, `scripts/`, `tests/`, `paper/`, `data/`, `decks/`, `docs/` and, inside `docs/cad/`, the CAD files.
3. Open a terminal in that folder and run (replace the address with your repository's):

```
git init
git add .
git commit -m "Twin-engine fighter study: models, CAD, website, paper"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/twin-engine-fighter.git
git push -u origin main
```
   Use the terminal rather than the website's upload button: the website uploader accepts only 100 files at a time and the CAD folder has more than 800 files.
4. On GitHub open **Settings > Pages**. Under *Build and deployment* choose **Deploy from a branch**, branch **main**, folder **/docs**, and save. After a minute or two the website is at `https://YOUR-USERNAME.github.io/twin-engine-fighter/`.
5. Pages that will be live: `index.html` (research portal), `assembly.html` (CAD assembly studio), `analysis.html`, `parts.html`, `learn.html` (learning hub), `downloads.html` (every CAD file) and `paper.pdf`.

Run the code: `pip install -r requirements.txt`, then `PYTHONPATH=src python3 -m pytest tests` (see `README.md` for every script).

Choose a licence yourself (GitHub's "Add file > Create new file > LICENSE" offers templates). Without one, others may view the project but have no permission to reuse it.
Add your own name and email in `docs/index.html` and the paper if you want them shown.
