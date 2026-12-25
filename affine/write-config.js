// Runs before AFFiNE starts: makes the suite its only sign-in. Written to
// /app so it never overwrites a config.json in the AFFiNE config folder.
const fs = require("fs");

const secret = process.env.AFFINE_OIDC_SECRET;
if (!secret) throw new Error("AFFINE_OIDC_SECRET is not set");

fs.writeFileSync(
  "/app/config.json",
  JSON.stringify({
    auth: { allowSignup: false, allowSignupForOauth: true },
    oauth: {
      providers: {
        oidc: {
          clientId: "affine",
          clientSecret: secret,
          // Must match ISSUER in src/api/oidc/router.py.
          issuer: "http://api:8000/oidc",
          allowPrivateNetwork: true,
        },
      },
    },
  }),
);
