"""BioGuard entrypoint; platform integration loads only when started."""

def main():
    from app.bootstrap import run
    run()


if __name__ == "__main__":
    main()
