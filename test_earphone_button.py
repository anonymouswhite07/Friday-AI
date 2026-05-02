"""Test script for earphone media button presses"""
from pynput import keyboard

def on_press(key):
    try:
        # Check if the key corresponds to a media control
        if key in [keyboard.Key.media_play_pause, keyboard.Key.media_next, keyboard.Key.media_previous]:
            print(f"\n[🔔 SUCCESS] Hardware button intercepted: {key}")
            print(">>> JARVIS would wake up now! <<<")
        else:
            # Just print the regular key to show it's working
            print(f"Ignored key: {key}")
            
    except Exception as e:
        print(f"Error: {e}")

print("=====================================================")
print("          EARPHONE BUTTON TESTER ACTIVE")
print("=====================================================")
print("Click the button on your bluetooth earphone...")
print("(Press Esc or Ctrl+C on your keyboard to quit)\n")

def on_release(key):
    if key == keyboard.Key.esc:
        return False # Stop listener

with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
    listener.join()
