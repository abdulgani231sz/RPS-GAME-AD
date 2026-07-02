#!/usr/bin/env python3
"""
Rock Paper Scissors — Advanced Edition
Author: tubakhxn (original), rebuilt with a cleaner architecture.
License: MIT

Run:
    python main.py                 # webcam 0, best-of-5
    python main.py --camera 1      # pick a different camera
    python main.py --best-of 3     # shorter match
    python main.py --no-music      # skip background music
    python main.py --no-mirror     # don't flip the camera feed
"""
import argparse
import os
import time
from enum import Enum, auto

import cv2

from rps import config, ui
from rps.assets import generate_all
from rps.game_logic import Match, Gesture
from rps.hand_detector import HandDetector, GestureSmoother
from rps.sound import SoundBoard


class State(Enum):
    MENU = auto()
    COUNTDOWN = auto()
    CAPTURE = auto()
    RESULT = auto()
    MATCH_OVER = auto()


def parse_args():
    p = argparse.ArgumentParser(description="Webcam Rock-Paper-Scissors")
    p.add_argument("--camera", type=int, default=0, help="camera index")
    p.add_argument("--best-of", type=int, default=config.DEFAULT_BEST_OF,
                    help="rounds needed to decide a match (odd number recommended)")
    p.add_argument("--no-music", action="store_true", help="disable background music")
    p.add_argument("--no-mirror", action="store_true", help="don't flip the camera feed")
    p.add_argument("--wait", action="store_true", help="pause for Enter before opening the camera")
    return p.parse_args()


def ensure_assets():
    needed = ["Rock.png", "Paper.png", "Scissor.png"]
    if not all(os.path.exists(os.path.join(config.IMG_DIR, f)) for f in needed):
        print("[RPS] Generating placeholder art + sound effects...")
        generate_all()


def load_overlays():
    imgs = {}
    for gesture, filename in [(Gesture.ROCK, "Rock.png"),
                               (Gesture.PAPER, "Paper.png"),
                               (Gesture.SCISSORS, "Scissor.png")]:
        raw = cv2.imread(os.path.join(config.IMG_DIR, filename))
        imgs[gesture] = ui.scale_overlay(raw)
    return imgs


def main():
    args = parse_args()
    ensure_assets()
    overlays = load_overlays()
    sound = SoundBoard(enabled=not args.no_music)
    if not args.no_music:
        sound.play_loop(config.MUSIC_BG, volume=0.25)

    if args.wait:
        input("[RPS] Press Enter when your camera window is ready to come forward...")

    detector = HandDetector(detection_con=config.DETECTION_CONFIDENCE,
                             track_con=config.TRACKING_CONFIDENCE)
    smoother = GestureSmoother(config.GESTURE_SMOOTHING_FRAMES, config.MIN_STABLE_VOTES)
    match = Match(best_of=args.best_of)

    cap = cv2.VideoCapture(args.camera)
    cap.set(3, config.CAM_WIDTH)
    cap.set(4, config.CAM_HEIGHT)
    if not cap.isOpened():
        print(f"[RPS] ERROR: could not open camera index {args.camera}")
        return
    cv2.namedWindow(config.WINDOW_NAME, cv2.WINDOW_NORMAL)

    state = State.MENU
    frame_counter = 0
    last_result = None
    p_time = 0.0
    computer_choice_for_display = Gesture.ROCK

    print("[RPS] Ready. SPACE = start/confirm, R = reset score, Q = quit.")

    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            time.sleep(0.05)
            continue
        if not args.no_mirror:
            frame = cv2.flip(frame, 1)

        frame = detector.process(frame, draw_hands=(state == State.CAPTURE))
        faces = detector.find_faces(frame)
        ui.draw_face_boxes(frame, faces)

        reading = detector.read_hand(frame)
        fingers = reading.fingers_up if reading else []
        ui.draw_finger_indicators(frame, fingers, config.CAM_HEIGHT)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        if key == ord('r'):
            match.reset()
            state = State.MENU

        # ------------------------------------------------------------ #
        if state == State.MENU:
            ui.draw_menu(frame, config.CAM_WIDTH, config.CAM_HEIGHT, match.best_of)
            if key == ord(' '):
                match.reset()
                smoother.reset()
                frame_counter = 0
                state = State.COUNTDOWN

        elif state == State.COUNTDOWN:
            ui.place_overlay(frame, overlays[Gesture.ROCK], faces, config.CAM_WIDTH, config.CAM_HEIGHT)
            frame_counter += 1
            step = frame_counter // config.COUNTDOWN_FRAMES_PER_NUMBER
            number = 3 - step
            if frame_counter % config.COUNTDOWN_FRAMES_PER_NUMBER == 1:
                sound.play(config.SOUND_COUNTDOWN)
            if number > 0:
                ui.draw_countdown(frame, str(number))
            if reading and reading.gesture:
                smoother.push(reading.gesture)
            if frame_counter >= config.COUNTDOWN_FRAMES_PER_NUMBER * 3:
                state = State.CAPTURE
                frame_counter = 0

        elif state == State.CAPTURE:
            if reading and reading.gesture:
                smoother.push(reading.gesture)
            ui.draw_countdown(frame, "GO!")
            frame_counter += 1
            if frame_counter >= 6:  # brief capture window
                player_gesture = smoother.stable_gesture() or Gesture.ROCK
                last_result = match.play_round(player_gesture)
                computer_choice_for_display = last_result.computer
                if last_result.outcome.name == "PLAYER_WIN":
                    sound.play(config.SOUND_WIN)
                elif last_result.outcome.name == "COMPUTER_WIN":
                    sound.play(config.SOUND_LOSE)
                else:
                    sound.play(config.SOUND_TIE)
                smoother.reset()
                frame_counter = 0
                state = State.MATCH_OVER if match.is_over else State.RESULT

        elif state == State.RESULT:
            ui.place_overlay(frame, overlays[computer_choice_for_display], faces,
                              config.CAM_WIDTH, config.CAM_HEIGHT)
            if last_result:
                ui.draw_result_text(frame, last_result.message)
            frame_counter += 1
            if frame_counter >= config.RESULT_DISPLAY_FRAMES:
                frame_counter = 0
                state = State.COUNTDOWN

        elif state == State.MATCH_OVER:
            ui.place_overlay(frame, overlays[computer_choice_for_display], faces,
                              config.CAM_WIDTH, config.CAM_HEIGHT)
            ui.draw_match_over(frame, match, config.CAM_WIDTH, config.CAM_HEIGHT)
            if frame_counter == 0:
                sound.play(config.SOUND_MATCH_WIN)
                frame_counter = -1  # play sound once
            if key == ord(' '):
                match.reset()
                state = State.MENU

        # ------------------------------------------------------------ #
        if state not in (State.MENU, State.MATCH_OVER):
            ui.draw_scoreboard(frame, match, config.CAM_WIDTH, config.CAM_HEIGHT)
            ui.draw_streak(frame, match, config.CAM_WIDTH)

        c_time = time.time()
        fps = 1 / (c_time - p_time) if (c_time - p_time) > 0 else 0.0
        p_time = c_time
        ui.draw_fps(frame, fps, config.CAM_WIDTH)

        cv2.imshow(config.WINDOW_NAME, frame)

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
