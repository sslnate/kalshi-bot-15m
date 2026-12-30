BTC KALSHI SIGNAL BOT — MOBILE CLOUD PACKAGE

This package is prepared for deployment from GitHub to Streamlit Community Cloud,
or as a Docker web service on a cloud host such as Render.

WHAT IS INCLUDED
- app.py: phone-friendly Streamlit dashboard
- requirements.txt: Python packages
- .streamlit/config.toml: Streamlit server/theme settings
- Dockerfile: container build for cloud hosting

IMPORTANT LIMITS
- This is a read-only signal dashboard. It does not place trades.
- It uses public exchange/market endpoints; no exchange or Kalshi trading keys are needed.
- The signal strength is heuristic, not a calibrated probability or verified edge.
- Confirm Kalshi's exact contract strike and settlement rules. Spot exchange prices can differ from settlement reference values.
- Free hosted tiers may sleep or pause when idle; they are not a guaranteed 24/7 always-on service. A paid always-on instance may be required for continuous operation.
- The app has not been live-tested against your Kalshi account or validated for profitability.

EASIEST HOSTING: STREAMLIT COMMUNITY CLOUD
1. Create/sign in to GitHub: https://github.com/
2. Create a new repository. A public repository is simplest for the free Community Cloud workflow.
3. Upload all files and folders from this package to the repository root (including the .streamlit folder).
4. Visit https://share.streamlit.io/ and sign in with GitHub.
5. Choose Create app, select your repository and branch, and set the main file path to app.py.
6. Deploy. Streamlit will provide a shareable https://....streamlit.app URL.
7. Open that URL in Safari on your iPhone. Use Share > Add to Home Screen to make it app-like.

For private GitHub repositories, Community Cloud requires additional repository authorization.
Community Cloud may sleep after inactivity; see current Streamlit plan/status documentation.

ALWAYS-ON HOSTING
For a continuously running service, deploy this repository as a Docker web service on a host
that offers an always-on paid instance. The included Dockerfile listens on the PORT environment
variable. Review the host's current pricing and configure access controls before deploying.
Do not put API secrets in source code or a public repository.

DOCUMENTATION
- Streamlit deployment: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy
- Streamlit Community Cloud: https://docs.streamlit.io/deploy/streamlit-community-cloud
- Render Docker deployment: https://render.com/docs/docker
