- rietx needs `pydantic` 2.10.1 or later, where it accepted 2.6 (#2654).
  Under 2.6 and 2.7 `import rietx` raised. Under 2.8 and 2.9 `search_kvector` could not be imported, and under 2.10.0 `capabilities()` raised.
