# A short history of CAPTCHA

CAPTCHA stands for Completely Automated Public Turing test to tell Computers and Humans Apart. Early versions asked people to read distorted letters; later, reCAPTCHA used the same effort to digitize books. Sites still ask visitors to verify you are human, and the classic "I'm not a robot" checkbox became one of the most clicked buttons on the web.

Modern systems such as Cloudflare Turnstile try to avoid puzzles altogether. They look at browser signals in the background and only fall back to a challenge when something seems off. That shift matters for accessibility: distorted text and image grids are hard for people using screen readers, and audio alternatives are often worse.

For site owners the question is no longer whether to use a challenge but how often. Every extra step costs real users time, and attackers increasingly pay low-wage workers or use AI models to solve puzzles. Rate limits, account reputation and anomaly detection usually do more than a CAPTCHA alone. Access denied pages and blocked requests should be rare for legitimate visitors, and when they happen the page should explain what to do next.

In short, CAPTCHA is a tool, not a strategy. Treat it as one layer among several, measure how many real people it stops, and remove it where it does not earn its place.
