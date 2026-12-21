# AI assistant use

An AI coding assistant helped draft and revise application code, migration files, documentation, and smoke checks. The implementation was run through a Docker production build, frontend lint, and API smoke checks. Before submission, team members should review and be ready to explain every changed module, especially authorization, upload validation, WebSocket tickets, embedding generation, and migrations.

The product's mock AI mode uses deterministic hashed bag-of-words vectors and does not send catalog or user content over the network. Live mode sends only public course fields and the user's question or interests to the configured OpenAI API. The API key is read from server environment variables and must not be committed.
