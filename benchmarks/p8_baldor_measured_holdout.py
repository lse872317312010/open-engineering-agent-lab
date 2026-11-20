"""Run the frozen Baldor measured-map holdout with the existing P8 entry points."""

from p8_measured_holdout import main

if __name__ == "__main__":
    main(
        default_source="p8-baldor-cross-source.json",
        default_source_software="Aalto Electric Drives Baldor constant-speed magnetic map",
    )
