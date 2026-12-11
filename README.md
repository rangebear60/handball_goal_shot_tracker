# Handball Goal Shot Tracker

A Python Tkinter desktop app for marking handball shot outcomes on a goal diagram and calculating conversion.

## Run

    python app.py

Requires Python 3.8+ with Tkinter (included with most Python installs). No other packages needed.

## How to use

1. Click anywhere on the goal diagram to mark where a shot went.
2. (Optional) type a player name.
3. Press a save button: Goal, Saved, Blocked or Missed.
4. Watch the score summary and shot log update.

Goal and Saved shots must be inside the goal. Blocked and Missed shots can be marked anywhere, including outside the frame.

## Shortcuts

- G / S / B / M: save the marked shot as Goal / Saved / Blocked / Missed
- Ctrl+Z: undo last shot
- Esc: clear the marker

## Summary metrics

- Conversion rate = goals / total shots
- On-target rate = (goals + saved) / total shots
- Keeper save rate = saved / (goals + saved)

Each goal zone also shows goals / shots in its corner. Shots can be exported to CSV.
