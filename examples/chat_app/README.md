# Put an agent in your own app

A deployment of Loamz Agents answers your customers through [AG-UI](https://docs.ag-ui.com), the protocol that `@ag-ui/client` and CopilotKit speak. This example is the one piece you write: your server, between your customers' browsers and the deployment.

```
browser ──AG-UI──▶ your server ──AG-UI + key + customer──▶ Loamz Agents
                   (server.py)
```

## Run it

1. In Loamz Agents, open the agent, then **Deployments**. Make one, have an admin approve what it may use, switch it on and make a key.
2. Start the server with the deployment's id and key. The key stays on this server and never goes to a browser.

   ```bash
   LOAMZ_URL=https://agents.example.com LOAMZ_DEPLOYMENT=dep_... LOAMZ_DEPLOYMENT_KEY_FILE=key.txt \
     uv run python examples/chat_app/server.py
   ```

3. Point your page at `http://localhost:8010/agent`, for example with `new HttpAgent({ url: "/agent" })` from `@ag-ui/client`.

To check it without a page, use the official client:

```bash
cd examples/chat_app && npm install && APP_URL=http://127.0.0.1:8010 npm run check
```

## What your server must do

- **Name the customer from your own sign-in.** `signed_in()` decides who the customer is, and Loamz keeps each customer's threads apart by that name. Never take it from the request body or from a header the browser sets. The demo cookie stands in for your sign-in.
- **Keep the key.** Anyone with the key can talk to the deployment as any customer. Keep it on the server and revoke it in Loamz if it leaks; two keys can be live at once, so you can replace one without downtime.
- **Pass the rest through.** Loamz reads only the newest message of each request and keeps the conversation itself, so a browser cannot change what the agent said before. Sending the same message again, or coming back to a thread, never answers twice.

## What the agent can see

A deployment reads only what an admin approved for it, and every customer of your app can see all of that. Records that belong to one customer come from your own tools: connect an MCP server to the workspace, and each call carries the customer's name in the `Loamz-User` header, set by Loamz and never by the model. Your tool must check that header before it returns anything.

Before a tool that can change something runs, the agent asks the customer. The run ends with an interrupt, and the next run answers it in `resume`.
