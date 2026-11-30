import sys

from runner import banner

if __name__ == "__main__":
    print(banner(), file=sys.stderr)
    sys.exit(2)
