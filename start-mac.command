#!/bin/bash
# Sets up Python packages in .venv the first time, then builds and opens the reader.
cd "$(dirname "$0")" || exit 1

python=""
for name in python3.13 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13; do
  if command -v "$name" > /dev/null; then python="$name"; break; fi
done

if [ -z "$python" ]; then
  echo "Python 3.13 was not found. Install it from https://www.python.org/downloads/ and open this file again."
elif { [ -d .venv ] || "$python" -m venv .venv; } && .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt; then
  .venv/bin/python build.py "$@"
else
  echo "The packages could not be installed. Check your internet connection and open this file again."
fi

[ -t 0 ] && read -r -p "Press Enter to close this window. "
