#!/usr/bin/env python3
"""
Remote-control agent: lets Claude control the Linux desktop via computer use.

System requirements:
    sudo apt-get install scrot xdotool

Usage:
    python remote_control.py "open a terminal and run ls"
    python remote_control.py          # interactive mode
"""

import base64
import subprocess
import sys

import anthropic

client = anthropic.Anthropic()

DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 800

SYSTEM = (
    "You are a computer-use agent that controls a Linux desktop. "
    "Always start by taking a screenshot to see the current state of the screen. "
    "Use the computer tool to interact with the desktop: click buttons, type text, "
    "open applications, and navigate the UI. "
    "After each action, take a screenshot to verify the result before continuing."
)

TOOLS = [
    {
        "type": "computer_20241022",
        "name": "computer",
        "display_width_px": DISPLAY_WIDTH,
        "display_height_px": DISPLAY_HEIGHT,
        "display_number": 1,
    },
    {
        "type": "bash_20241022",
        "name": "bash",
    },
    {
        "type": "text_editor_20241022",
        "name": "str_replace_editor",
    },
]


def take_screenshot() -> str:
    """Capture the screen and return as base64-encoded PNG."""
    result = subprocess.run(
        ["scrot", "--format", "png", "-"],
        capture_output=True,
        check=True,
    )
    return base64.standard_b64encode(result.stdout).decode()


def run_bash(command: str) -> str:
    """Run a shell command and return combined stdout/stderr."""
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = result.stdout
    if result.stderr:
        output += result.stderr
    return output or "(no output)"


def _build_xdotool_cmd(action: str, inp: dict) -> list[str] | None:
    coord = inp.get("coordinate", [0, 0])
    x, y = int(coord[0]), int(coord[1])

    if action == "left_click":
        return ["xdotool", "mousemove", str(x), str(y), "click", "1"]
    if action == "right_click":
        return ["xdotool", "mousemove", str(x), str(y), "click", "3"]
    if action == "double_click":
        return ["xdotool", "mousemove", str(x), str(y), "click", "--repeat", "2", "1"]
    if action == "mouse_move":
        return ["xdotool", "mousemove", str(x), str(y)]
    if action == "type":
        return ["xdotool", "type", "--clearmodifiers", inp.get("text", "")]
    if action == "key":
        return ["xdotool", "key", inp.get("key", "").replace("+", "+")]
    if action == "scroll":
        direction = inp.get("direction", "down")
        amount = int(inp.get("amount", 3))
        button = "4" if direction == "up" else "5"
        cmd = ["xdotool", "mousemove", str(x), str(y)]
        for _ in range(amount):
            cmd += ["click", button]
        return cmd
    if action == "left_click_drag":
        start = inp.get("start_coordinate", [x, y])
        sx, sy = int(start[0]), int(start[1])
        return [
            "xdotool",
            "mousemove", str(sx), str(sy),
            "mousedown", "1",
            "mousemove", str(x), str(y),
            "mouseup", "1",
        ]
    return None


def handle_tool(name: str, tool_input: dict) -> list[dict]:
    """Dispatch a tool call and return the content list for the tool result."""
    if name == "computer":
        action = tool_input.get("action")

        if action == "screenshot":
            data = take_screenshot()
            return [
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/png", "data": data},
                }
            ]

        cmd = _build_xdotool_cmd(action, tool_input)
        if cmd:
            subprocess.run(cmd, check=False)
        return [{"type": "text", "text": f"Action '{action}' executed."}]

    if name == "bash":
        output = run_bash(tool_input.get("command", ""))
        return [{"type": "text", "text": output}]

    if name == "str_replace_editor":
        cmd_type = tool_input.get("command")
        path = tool_input.get("path", "")
        try:
            if cmd_type == "view":
                output = run_bash(f"cat '{path}'")
            elif cmd_type == "create":
                with open(path, "w") as f:
                    f.write(tool_input.get("file_text", ""))
                output = f"Created {path}"
            elif cmd_type == "str_replace":
                with open(path) as f:
                    content = f.read()
                content = content.replace(tool_input.get("old_str", ""), tool_input.get("new_str", ""), 1)
                with open(path, "w") as f:
                    f.write(content)
                output = f"Replaced in {path}"
            else:
                output = f"Unsupported editor command: {cmd_type}"
        except Exception as exc:
            output = f"Error: {exc}"
        return [{"type": "text", "text": output}]

    return [{"type": "text", "text": f"Unknown tool: {name}"}]


def run(task: str) -> None:
    messages: list[dict] = [{"role": "user", "content": task}]
    print(f"\nTask: {task}\n")

    while True:
        response = client.beta.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
            betas=["computer-use-2024-10-22"],
        )

        messages.append({"role": "assistant", "content": response.content})

        for block in response.content:
            if hasattr(block, "text") and block.text:
                print(f"Agent: {block.text}")

        if response.stop_reason != "tool_use":
            break

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  → {block.name}({block.input})")
            content = handle_tool(block.name, block.input)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                }
            )

        messages.append({"role": "user", "content": tool_results})


def main() -> None:
    if len(sys.argv) > 1:
        run(" ".join(sys.argv[1:]))
        return

    print("Remote-Control Agent — type a task or 'quit' to exit.\n")
    while True:
        try:
            task = input("Task: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not task:
            continue
        if task.lower() in ("quit", "exit", "q"):
            break
        run(task)


if __name__ == "__main__":
    main()
