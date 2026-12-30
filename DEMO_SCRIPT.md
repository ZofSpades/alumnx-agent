# Demo video script (2 to 3 minutes)

Live app: https://alumnx-agent-psi.vercel.app/
Repo: https://github.com/ZofSpades/alumnx-agent

Before you record:
- Open the live URL once and wait for the first answer. The free backend sleeps after about 15 minutes.
- Use a fresh browser window. Close other tabs, the terminal and any editor that shows `.env`.
- Do not show keys, env values or the MCP link. The admin token field hides the text, but type it off-camera or cut that part.
- Use only the made-up test resume.

## 0:00 - 0:10  Intro
**Show:** the chat home page.
**Say:** "Hi, I am Varun. This is Alumnx Assistant, the working agent for Scopes one, two and three. The link is in the submission form."

## Scope 1 - Knowledge Base chat (0:10 - 0:55)
**Show:** click "Test account" (one click), then click the suggestion "What are the fees for the AI FDE Accelerator?".
**Show:** the answer, the source line, the cost line, and open "Agent trace (3 steps)".
**Say:** "Scope one. The answer comes only from the Knowledge Base in Postgres with pgvector. It shows the section source, the tokens, the estimated cost at list price, and the agent trace."
**Show:** type "Do you offer EMI or instalment payments for the course fee?".
**Say:** "When the Knowledge Base has no answer, it says so and logs the question as a knowledge gap."
**Show:** type "When does the next cohort start?".
**Say:** "The chat is saved in Postgres, so memory stays across turns and reloads."

## Scope 2 - Resume and jobs (0:55 - 1:45)
**Show:** type "Find Python backend jobs in Hyderabad".
**Say:** "Scope two. A keyword search uses only the read-only jobs MCP tools."
**Show:** the job cards and click one "Open job on Alumnx Jobs" link.
**Show:** click the paperclip and upload `backend/data/test_resumes/test_resume.docx`.
**Say:** "Now a made-up resume. The server reads the PDF or DOCX, removes phone and email, extracts a profile, and calls search jobs by resume."
**Show:** the profile summary and the ranked cards (fit score, matched, missing, learn next).
**Say:** "The model ranks the jobs and shows matched skills, missing skills and what to learn next. The write tool post job is blocked by an allow-list."

## Scope 3 - Feedback and dashboard (1:45 - 2:35)
**Show:** click "Happy" on an answer, then open "Dashboard".
**Show:** type the admin token in the password box and open the dashboard. (Do not show the value.)
**Say:** "Scope three. The dashboard keeps human feedback and AI evaluated sentiment separate."
**Show:** totals, "Satisfaction - Human provided", "Conversation sentiment - AI evaluated", knowledge gaps, cost by stage, and the conversations table.
**Say:** "Human values come from the buttons. AI values come from the sentiment model, which runs after every third user message. The token is not stored in the browser, so coming back asks for it again."
**Show:** click "Back to chat", then "Dashboard" again. The token box is empty.
**Say:** "All steps run on Gemini 3.1 Flash-Lite after the smoke test showed it matches the stronger model at about one sixth of the cost."

## 2:35 - 2:45  Close
**Show:** the repo page on GitHub.
**Say:** "Code, setup steps and test results are in the repository. Thanks."

Total target: about 2 minutes 40 seconds. If a run goes over, cut the second job search, not Scope 3.
