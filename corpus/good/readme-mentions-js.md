# example-app

A small dashboard for tracking deploys across environments.

## Running locally

Install dependencies with npm install, then npm run dev. The app is a single-page React application, so if you open the built index.html directly you will only see the message "You need to enable JavaScript to run this app." That is expected; serve the build folder with any static server instead.

## Configuration

Set DEPLOY_API_URL to the base URL of your deploy service and DEPLOY_TOKEN to a read-only token. Both can live in a .env file during development. In production, inject them through your platform's secret store.

## Contributing

Open an issue before starting large changes. Small fixes are welcome as pull requests; please include a test and keep each pull request focused on one change so that review stays quick.
