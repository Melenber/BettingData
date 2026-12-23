# racing.yml  version 1.1
name: Racing data
on:
  schedule:
    - cron: "30 8 * * *"
  workflow_dispatch:
permissions:
  contents: write
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install requests
      - run: python racing/racing_data.py runners
        working-directory: .
        env:
          RACING_API_USER: ${{ secrets.RACING_API_USER }}
          RACING_API_PASS: ${{ secrets.RACING_API_PASS }}
      - run: |
          mv runners.csv racing/
          git config user.name "racing-bot"
          git config user.email "bot@users.noreply.github.com"
          git add racing/runners.csv
          git commit -m "Update racing data" || echo "no changes"
          git push
