# ORION AI — OIDC sign-in and workspace roles

ORION's Streamlit interface supports optional OpenID Connect (OIDC) sign-in using Streamlit's native authentication APIs.

## Important security boundary

This is an authentication and navigation-control foundation for the Streamlit interface. It is not yet complete multi-tenant security:

- The allowlist assigns a role and organisation label to an authenticated email.
- Roles restrict which Streamlit pages appear in the navigation.
- The current SQLite stores are still shared by this single application deployment.
- The FastAPI service does not yet validate the Streamlit identity cookie or enforce per-organisation data access.
- The owner, submitter and reviewer names in Decision Governance remain self-reported.
- Do not treat the current configuration as a substitute for API authorisation, row-level tenant isolation, verified approval separation or production audit controls.

Keep require_login disabled until the OIDC provider and the Streamlit secrets are configured and tested. Once enabled, only allowlisted email addresses can enter the Streamlit workspace.

## Google OIDC setup

1. Create an OAuth 2.0 / OpenID Connect web client in Google Cloud Console.
2. Add the exact deployed ORION URL plus /oauth2callback as an authorised redirect URI.
3. Add the same URL to the ORION Streamlit auth.redirect_uri setting.
4. Copy the client ID and client secret into Streamlit Community Cloud → ORION app → Settings → Secrets.
5. Generate a long, random cookie_secret and store it only in Streamlit Secrets.
6. Add each permitted email to orion.users, with an approved role and organisation label.
7. Test with an allowlisted account, then an authenticated but non-allowlisted account.
8. Only after both tests behave correctly set require_login = true.

For local development, use http://localhost:8501/oauth2callback as the redirect URI and register it with the identity provider.

## Streamlit Community Cloud secrets template

Copy and complete the following in the app's Secrets settings. Never commit actual credentials.

    [auth]
    redirect_uri = "https://orion-enterprise-decision-intelligence-uvgg9dazrf2mgpfxfzdyrq.streamlit.app/oauth2callback"
    cookie_secret = "REPLACE_WITH_A_LONG_RANDOM_SECRET"
    client_id = "YOUR_GOOGLE_OIDC_CLIENT_ID"
    client_secret = "YOUR_GOOGLE_OIDC_CLIENT_SECRET"
    server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

    [orion]
    require_login = false

    [orion.users]
    "admin@example.com" = { role = "admin", organization = "Portfolio Workspace" }
    "analyst@example.com" = { role = "analyst", organization = "Portfolio Workspace" }
    "approver@example.com" = { role = "approver", organization = "Portfolio Workspace" }
    "viewer@example.com" = { role = "viewer", organization = "Portfolio Workspace" }

After testing, change require_login to true. Use actual email addresses you control; the example addresses above are placeholders.

## Roles currently implemented

| Role | Streamlit pages |
|---|---|
| admin | All workspaces |
| analyst | Analytics, modelling, data workbench, scenarios, optimisation and archive |
| approver | Executive overview, decision archive and decision governance |
| viewer | Executive overview and decision archive |

Roles are configured by an administrator in Streamlit Secrets. There is no self-service registration or password reset.

## Dependency

The app requires streamlit[auth]>=1.66.0,<2 for native OIDC support. The auth extra installs Authlib.
