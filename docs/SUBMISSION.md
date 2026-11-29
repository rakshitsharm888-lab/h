# Submission form text

**Challenges:** Track 1: Coding Task Factory (pick the matching option in the dropdown)

**Prototype Brief** (765/1024)

Click Task Factory (Track 1) is an automated pipeline that turns a clone of pallets/click 8.5.1 into Harbor 0.25 feature-development tasks. A provider (recorded proposals, or a live LLM with your own key) proposes a feature; deterministic gates decide. Gates: patch, upstream-name novelty, instruction completeness, solution leakage, diversity, every new test fails on the untouched repo, all tests pass with the reference patch (3 runs), and mutation testing. Five sample tasks (parameter rules, Duration type, help panels, command aliases, inherited defaults) each score nop=0.0 and oracle=1.0 in Harbor, keeping 2434 regression tests. Mutation detection: 91-100%. Notes: samples were authored by Claude and replayed; the live LLM path is tested only with a stub.

**Technology Stack** (415/1024)

Python 3.12 (pipeline uses the standard library only); Harbor 0.25.0; Docker; Git; pytest 8.4.2; Python ast module for API analysis and a custom mutation engine; target repository pallets/click 8.5.1 (commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1); optional Anthropic or OpenAI-compatible API for live generation; Anthropic Claude used to write the code and the recorded candidates; GitHub Actions for validation.

**GitHub Public Repository Link:** https://github.com/rakshitsharm888-lab/h

**Demo Video Link:** upload docs/demo.mp4 (YouTube unlisted, or Drive with "anyone with the link")

**Solution deck:** docs/solution_deck.pdf
