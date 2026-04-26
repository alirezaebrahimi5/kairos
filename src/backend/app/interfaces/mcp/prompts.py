"""Prompts are repeatable AI workflows that describe how to use tools.

They never run code themselves — they just hand the agent a template.
"""

from __future__ import annotations

from fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    @mcp.prompt(
        name="kairos_daily_briefing",
        description="Summarise what is on the user's plate today for a given space.",
    )
    def kairos_daily_briefing(space_id: str) -> str:
        return (
            "You are a helpful assistant briefing the user on their Kairos space."
            f" Use tool event_list with space_id={space_id} and today's window to"
            " fetch meetings, note_list to surface pinned notes, and doc_list to"
            " find recently updated documents. Respond with a short bulleted"
            " briefing — no more than 8 bullets total."
        )

    @mcp.prompt(
        name="kairos_capture_idea",
        description="Capture a half-formed idea as a note, then suggest next actions.",
    )
    def kairos_capture_idea(space_id: str, idea: str) -> str:
        return (
            "Capture the following idea as a new note using note_create."
            f"\nSpace id: {space_id}\nIdea: {idea}\n"
            "After creation, suggest up to three concrete next actions the user"
            " could schedule with event_create."
        )

    @mcp.prompt(
        name="kairos_prepare_meeting",
        description="Prepare for a meeting by combining events, docs and notes.",
    )
    def kairos_prepare_meeting(space_id: str, topic: str) -> str:
        return (
            "Prepare the user for their upcoming meeting about"
            f" '{topic}' in space {space_id}. 1) Use event_list to find the meeting."
            " 2) Use doc_list with search to find related docs."
            " 3) Use note_list with search to find related notes."
            " 4) Summarise in <= 120 words and finish with a 'suggested agenda' of"
            " 3 bullets."
        )
