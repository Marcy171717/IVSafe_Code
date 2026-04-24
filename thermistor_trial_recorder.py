#!/usr/bin/env python3
"""
Thermistor Trial Recorder
Records voltage readings from Arduino Nano 33 BLE over serial port.
9 trials: 3 conditions (still, shaking, fan) × 3 securing methods (blue_tape, tegaderm, double_tegaderm)
Each trial records for exactly 60 seconds.
"""

import argparse
import json
import time
import serial
import matplotlib.pyplot as plt


# Trial configuration: order is still×3, shaking×3, fan×3
# Within each condition: blue_tape, tegaderm, double_tegaderm
TRIALS = [
    # Blue tape across all conditions
    {"condition": "still",   "securing_method": "blue_tape"},
    {"condition": "shaking", "securing_method": "blue_tape"},
    {"condition": "fan",     "securing_method": "blue_tape"},
    # Tegaderm across all conditions
    {"condition": "still",   "securing_method": "tegaderm"},
    {"condition": "shaking", "securing_method": "tegaderm"},
    {"condition": "fan",     "securing_method": "tegaderm"},
    # Double tegaderm across all conditions
    {"condition": "still",   "securing_method": "double_tegaderm"},
    {"condition": "shaking", "securing_method": "double_tegaderm"},
    {"condition": "fan",     "securing_method": "double_tegaderm"},
]

TRIAL_DURATION = 60  # seconds
SERIAL_TIMEOUT = 1.0  # seconds


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Thermistor Trial Recorder - Record voltage data from Arduino"
    )
    parser.add_argument(
        "--port",
        type=str,
        default="COM3",
        help="Serial port (default: COM3)"
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=9600,
        help="Baud rate (default: 9600)"
    )
    return parser.parse_args()


def format_trial_name(trial):
    """Format trial name for display."""
    condition = trial["condition"].upper()
    method = trial["securing_method"].replace("_", " ").title()
    return f"{condition} — {method}"


def read_trial_data(ser, duration=TRIAL_DURATION):
    """
    Read serial data for the specified duration.
    Returns list of (elapsed_seconds, voltage) tuples.
    """
    data = []
    start_time = time.time()
    
    print(f"Recording for {duration} seconds...")
    

    while True:
        elapsed = time.time() - start_time
        
        # Check if we've exceeded the trial duration
        if elapsed >= duration:
            break
        
        # Calculate remaining time for timeout
        remaining = duration - elapsed
        ser.timeout = min(remaining, SERIAL_TIMEOUT)
        
        try:
            line = ser.readline()
            if not line:
                # Timeout occurred, continue to next iteration
                continue
            
            # Decode and strip whitespace
            line = line.decode("utf-8", errors="ignore").strip()
            
            # Expected format: "0.1234, " (float with 4 decimal places, comma, space)
            # Strip the comma before parsing
            line = line.rstrip(",").strip()
            
            # Try to parse as float
            try:
                voltage = float(line)
                data.append((elapsed, voltage))
            except ValueError:
                # Skip malformed lines
                continue
                
        except serial.SerialException as e:
            print(f"Serial error: {e}")
            continue
        except Exception as e:
            print(f"Error reading line: {e}")
            continue
    
    return data


def append_trial_to_json(condition, method, trial_data, filename="thermistor_data.json"):
    """Load existing JSON (if any), update this trial's entry, and save."""
    import os
    if os.path.exists(filename):
        with open(filename, "r") as f:
            json_data = json.load(f)
    else:
        json_data = {}

    json_data.setdefault(condition, {})[method] = trial_data

    with open(filename, "w") as f:
        json.dump(json_data, f, indent=2)
    print(f"Trial data saved to {filename}")


def generate_condition_plot(condition, all_data, ylim=None):
    """Generate, save, and show the plot for a single condition."""
    securing_methods = ["blue_tape", "tegaderm", "double_tegaderm"]
    colors = {"blue_tape": "blue", "tegaderm": "orange", "double_tegaderm": "green"}
    labels = {"blue_tape": "Blue Tape", "tegaderm": "Tegaderm", "double_tegaderm": "Double Tegaderm"}

    fig, ax = plt.subplots()

    for method in securing_methods:
        key = (condition, method)
        if key in all_data and all_data[key]:
            times = [entry[0] for entry in all_data[key]]
            voltages = [entry[1] for entry in all_data[key]]
            ax.plot(times, voltages, color=colors[method], label=labels[method])

    ax.set_xlabel("Elapsed Seconds")
    ax.set_ylabel("Voltage (V)")
    ax.set_title(condition.upper())
    ax.legend()
    ax.grid(True)
    ax.set_xlim(0, 60)
    if ylim is not None:
        ax.set_ylim(ylim)

    filename = f"plot_{condition}.png"
    fig.savefig(filename)
    print(f"Saved {filename}")
    plt.show()


def main():
    """Main function to run the trial recorder."""
    args = parse_arguments()
    
    # Connect to serial port
    print(f"Connecting to {args.port} at {args.baud} baud...")
    
    try:
        ser = serial.Serial(args.port, args.baud, timeout=SERIAL_TIMEOUT)
        # Wait for Arduino to reset
        time.sleep(2)
        # Clear any existing data in the buffer
        ser.reset_input_buffer()
    except serial.SerialException as e:
        print(f"Error opening serial port: {e}")
        return
    
    all_data = {}
    plotted_conditions = set()
    securing_methods = ["blue_tape", "tegaderm", "double_tegaderm"]

    for i, trial in enumerate(TRIALS):
        trial_num = i + 1
        total_trials = len(TRIALS)
        trial_name = format_trial_name(trial)

        print(f"\n{'='*50}")
        print(f"Trial {trial_num}/{total_trials}: {trial_name}")
        print(f"{'='*50}")
        input("Press Enter to begin recording...")

        ser.reset_input_buffer()

        print(f"Starting trial {trial_num}...")
        data = read_trial_data(ser, TRIAL_DURATION)

        condition, method = trial["condition"], trial["securing_method"]
        all_data[(condition, method)] = data

        print(f"Recorded {len(data)} data points.")
        append_trial_to_json(condition, method, data)

        # Plot any condition that just became complete
        for cond in ["still", "shaking", "fan"]:
            if cond not in plotted_conditions and all(
                (cond, m) in all_data for m in securing_methods
            ):
                print(f"\nAll {cond} trials complete — generating plot...")
                all_voltages = [v for pts in all_data.values() for _, v in pts]
                ylim = (min(all_voltages), max(all_voltages))
                generate_condition_plot(cond, all_data, ylim=ylim)
                plotted_conditions.add(cond)


    ser.close()
    print("\nAll trials complete!")


if __name__ == "__main__":
    main()