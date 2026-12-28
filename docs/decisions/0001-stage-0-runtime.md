# Decision 0001: Stage 0 runtime

## Question
How should ShopLite expose its three required endpoints before the FastAPI course?

## Options tried
- A standard-library HTTP server.
- Introducing FastAPI in Stage 0.

## Result
The standard-library server keeps Stage 0 focused on Git and project setup and adds no web framework dependency.

## Choice
Use `http.server` for the Stage 0 demo only. The Stage 2 FastAPI course will replace the transport layer
while retaining the service behaviour and tests.

## When to look again
At Stage 2, when the handbook introduces FastAPI, authentication, request models and API roles.
