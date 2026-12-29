import os
import sys
import shutil


def main():
    bot_dir = os.environ.get("MAKEFUN_BOT_DIR", "/bot")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    src = os.path.join(bot_dir, "PREDICTED.json")
    if not os.path.exists(src):
        if os.path.exists("PREDICTED.json"):
            src = "PREDICTED.json"
        else:
            print("missing PREDICTED.json", file=sys.stderr)
            return 1
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(src, os.path.join(out_dir, "PREDICTED.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
