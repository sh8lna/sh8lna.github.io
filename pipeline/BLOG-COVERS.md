# Blogger cover workflow

`/cover.svg` is the editable 1200×630 cover template supplied for شغلنا. Keep its colors and layout, and replace the two headline lines for each article.

Export a PNG before uploading it to Blogger:

```sh
python3 pipeline/render_blog_cover.py \
  --title-line-1 'headline line one' \
  --title-line-2 'headline line two' \
  --out assets/article-cover.png
```

The exporter uses local headless Chrome and does not contact Blogger. Review the PNG at full size before any upload. This preview branch includes `assets/blog-cover-cv-ats-2026.png` made from the template's existing headline. It has not been uploaded.
