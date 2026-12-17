# Kindle dashboard

A GitHub Action renders `dash.png` (weather for two places + countdowns, 1072x1448) every
30 minutes and publishes it to the `image` branch. A small script on the
jailbroken Kindle downloads that picture and shows it on screen.

## One-time setup
1. Create a **public** repo named `kindle-dash` on GitHub and upload all of these files
   (keep the folder structure, including `.github/workflows/render.yml`).
2. Repo **Settings → Actions → General → Workflow permissions → Read and write**.
3. **Actions** tab → *Render Kindle dashboard* → **Run workflow**. A minute later an
   `image` branch appears containing `dash.png`.
4. In `kindle/kindle-dash.sh`, replace `YOURNAME` with your GitHub username.
5. Copy `kindle/kindle-dash.sh` to the Kindle's `documents` folder, Wi-Fi on, tap it.

## Day to day
- Edit `dates.txt` on github.com (pencil icon). The picture updates within a couple of minutes.
- Format: `START|Label|END|forecast` (END and `forecast` optional).
- Change places or screen size in `config.json`. This project is set for a Paperwhite 4 (1072x1448);
  the basic Kindle (10th gen) would be 600x800.

## Notes
- The repo is public, so the labels in `dates.txt` are public too.
- GitHub pauses scheduled workflows after ~60 days with no repo activity. Any edit to
  `dates.txt` (or clicking *Run workflow*) wakes it up again.
- Weather data: Open-Meteo (free, no key).
- Fonts: Inter, SIL Open Font License.
