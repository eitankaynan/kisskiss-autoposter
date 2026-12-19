# Kiss Kiss auto-poster

Posts approved photos to @kisskisstattoo on their scheduled date, through Instagram's official API.

- `posts.json`: the queue. Each post has a date, a time (Los Angeles), an image, a caption and a status.
  Only `"status": "approved"` posts go out. After posting, the status becomes `"posted"` with the Instagram id.
- `images/`: the photos, cropped to 4:5. This repo must be **public** so Instagram can fetch them.
- `.github/workflows/post.yml`: runs every hour and posts anything due. Run it by hand from the Actions tab.
- `.github/workflows/refresh-token.yml`: renews the Instagram token twice a month.

Secrets (Settings > Secrets and variables > Actions):
- `IG_TOKEN`: long-lived Instagram access token for kisskisstattoo
- `IG_USER_ID`: optional, the account id
- `GH_PAT`: GitHub token with secrets write access for this repo (for the refresh)
