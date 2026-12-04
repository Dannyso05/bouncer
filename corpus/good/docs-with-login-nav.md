[Home](/) · [Docs](/docs) · [Log in to continue to your dashboard](/login)

# Authentication

All API requests must include a bearer token in the Authorization header. Tokens are created in the dashboard under Settings, API keys, and can be scoped to read-only or read-write access.

Tokens expire after ninety days by default. You can rotate a token at any time; the old token keeps working for one hour so that running jobs are not interrupted. If a request arrives with an expired or revoked token, the API returns status 401 with an error code that tells you which case applies.

For server-to-server use, prefer short-lived tokens issued through the OAuth client-credentials flow. Store client secrets in your secret manager, never in source control, and give each service its own client so that you can revoke one without affecting the others.

Rate limits apply per token. The response headers report how many requests remain in the current window, and well-behaved clients should slow down as that number approaches zero rather than waiting for a 429 response.
