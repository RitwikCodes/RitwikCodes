# Install the profile and daily refresh

1. Extract this ZIP. Upload its contents into the root of the **default branch** in [RitwikCodes/RitwikCodes](https://github.com/RitwikCodes/RitwikCodes). Keep the `.github` folder intact. The top-level `README.md` and SVG files sit beside it.
2. Check that both of these paths appear on GitHub. If the web upload skips the folder, create the two files through GitHub's **Add file → Create new file** using these full paths and copy in their contents.

   - `.github/workflows/refresh-profile-stats.yml`
   - `.github/scripts/refresh_profile_stats.py`

3. Open **Actions → Refresh profile stats → Run workflow** to verify the first run. Adding the workflow to the default branch also triggers a run. The schedule is **03:23 UTC daily**.

GitHub supplies the workflow token. The workflow requires permission to commit the two SVG cards to the default branch. If repository rules block that push, the run log will report the error. You can review it in the **Actions** tab.

The stats use GitHub’s public contributions calendar, public non-fork repositories and their stars, public PR and issue searches, and language bytes from GitHub’s repository API. The contribution image shows the most recent 18 weeks. The statistics cover the public calendar range GitHub returns. A failed or inconsistent fetch leaves the last successful images in place. GitHub may delay scheduled runs, and a public repository’s scheduled workflows can be disabled after 60 days without activity.

[GitHub schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
