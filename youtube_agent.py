#!/usr/bin/env python3
"""YouTube agent that opens YouTube in the browser using the Anthropic SDK."""

import urllib.parse
import webbrowser

import anthropic
from anthropic import beta_tool

client = anthropic.Anthropic()

SYSTEM = (
    "You are a helpful YouTube assistant. "
    "When the user wants to open YouTube, watch a video, or search for something on YouTube, "
    "use the open_youtube tool. "
    "For searches, pass the search query via the 'query' parameter. "
    "To open a specific video, pass its full URL via the 'url' parameter. "
    "To open the YouTube homepage, call open_youtube with no arguments."
)


@beta_tool
def open_youtube(url: str = "", query: str = "") -> str:
    """Open YouTube in the default web browser.

    Args:
        url: A full YouTube URL to open (e.g. https://www.youtube.com/watch?v=...).
             Leave empty when using a search query instead.
        query: A search term to look up on YouTube (e.g. "lofi hip hop").
               Leave empty when providing a direct URL.
    """
    if query:
        encoded = urllib.parse.quote_plus(query)
        target = f"https://www.youtube.com/results?search_query={encoded}"
    elif url:
        target = url
    else:
        target = "https://www.youtube.com"

    webbrowser.open(target)
    return f"Opened {target} in the browser."


def run(query: str) -> None:
    runner = client.beta.messages.tool_runner(
        model="claude-opus-4-7",
        max_tokens=1024,
        system=SYSTEM,
        tools=[open_youtube],
        messages=[{"role": "user", "content": query}],
    )
    for message in runner:
        for block in message.content:
            if block.type == "text" and block.text:
                print(f"Agent: {block.text}")


def main() -> None:
    print("YouTube Agent — type a request or 'quit' to exit.\n")
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            break
        run(user_input)


if __name__ == "__main__":
    main()
