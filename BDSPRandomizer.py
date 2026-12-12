"""Entry point: GUI by default, '--cli' for the command line."""
import sys

def main():
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        from bdsprand.cli import main as cli_main
        sys.exit(cli_main())
    from bdsprand.gui import main as gui_main
    gui_main()

if __name__ == "__main__":
    main()
