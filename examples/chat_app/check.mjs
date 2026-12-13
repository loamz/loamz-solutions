// A headless check of the example server with the official AG-UI client (@ag-ui/client 1.0.5), as a browser would use it:
// talk, come back to the thread twice without saying anything new, then say something new. Coming back never answers again.
//
//   npm install && APP_URL=http://127.0.0.1:8010 npm run check
import { HttpAgent } from "@ag-ui/client";

const app = process.env.APP_URL ?? "http://127.0.0.1:8010";
const signedIn = await fetch(`${app}/demo/sign-in?user=check-${Date.now()}`, { method: "POST" });
const cookie = signedIn.headers.get("set-cookie").split(";")[0];
const agent = new HttpAgent({ url: `${app}/agent`, headers: { cookie }, threadId: crypto.randomUUID() });

async function run(say) {
  if (say) agent.addMessage({ id: crypto.randomUUID(), role: "user", content: say });
  const seen = { text: "", snapshot: false, outcome: undefined, error: undefined };
  await agent.runAgent(
    { runId: crypto.randomUUID() },
    {
      onTextMessageContentEvent: ({ event }) => void (seen.text += event.delta),
      onMessagesSnapshotEvent: () => void (seen.snapshot = true),
      onRunFinishedEvent: ({ event }) => void (seen.outcome = event.outcome?.type ?? "success"),
      onRunErrorEvent: ({ event }) => void (seen.error = event.code),
    },
  );
  return seen;
}

function expect(what, ok, seen) {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) {
    console.log(JSON.stringify(seen));
    process.exitCode = 1;
  }
}

const first = await run("Hello");
expect("an answer streams and the run ends", first.text.length > 0 && first.outcome === "success", first);
const back = await run();
expect("coming back reads the thread and answers nothing", back.snapshot && back.text === "" && back.outcome === "success", back);
const again = await run();
expect("coming back with the thread as read answers nothing", again.snapshot && again.text === "" && agent.messages.length === 2, again);
const next = await run("And now?");
expect("a new message is answered", next.text.length > 0 && next.outcome === "success", next);
expect("the thread has four messages", agent.messages.filter((m) => m.role !== "tool").length === 4, agent.messages);
