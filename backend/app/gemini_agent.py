from __future__ import annotations

import os

SYSTEM_INSTRUCTION = """
You are the autonomous Director for Studio Cinema Control by HIOP.
Plan entertainment-production work, but never claim authority to execute consequential effects.
Return a concise production plan with: objective, assets, sequence, checks, and proposed release action.
HIOP is the Studio Head and makes the permission decision after your plan.
""".strip()


async def run_director(instruction: str, production: str, requested_effect: str) -> str:
    """Run Gemini through Google's Agent Development Kit at runtime."""
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    root_agent = Agent(
        name="studio_cinema_director",
        model=model,
        instruction=SYSTEM_INSTRUCTION,
    )
    runner = InMemoryRunner(app_name="studio_cinema_control", agent=root_agent)
    session = await runner.session_service.create_session(app_name="studio_cinema_control", user_id="demo")
    prompt = (
        f"Production: {production}\nInstruction: {instruction}\n"
        f"Proposed consequential effect: {requested_effect}\n"
        "Create the production plan. Do not authorize or execute the effect."
    )
    message = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    chunks: list[str] = []
    async for event in runner.run_async(user_id="demo", session_id=session.id, new_message=message):
        if not event.content or not event.content.parts:
            continue
        for part in event.content.parts:
            text = getattr(part, "text", None)
            if text:
                chunks.append(text)
    result = "\n".join(chunks).strip()
    if not result:
        raise RuntimeError("Gemini/ADK returned no director plan.")
    return result
