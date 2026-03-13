# salesforce-metadata

SFDX project for the Salesforce org (`sftutor`). API version 62.0.

## Contents

All metadata lives under `force-app/main/default/`:

| Path | What |
|---|---|
| `pages/SegmentationActivation.page` | Visualforce page embedding the Heroku Flask app in an iframe with a navigation bar (Home, Campaigns, Segments, Activations, Orchestration) |
| `pages/SegmentationActivation.page-meta.xml` | Metadata for the VF page |
| `cspTrustedSites/MarketingMagicHeroku.cspTrustedSite-meta.xml` | CSP trusted site entry allowing the Heroku app URL |
| `tabs/S_A.tab-meta.xml` | Custom tab for the S&A Visualforce page |

This is a thin integration layer — the Salesforce org hosts a VF page that iframes the Flask app running on Heroku.
