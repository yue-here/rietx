- `progress=True` and `progress=False` are refused, and the message says what
  the argument takes. `progress=True` used to print its lines and then close
  the program's standard output, so the next `print` failed.
