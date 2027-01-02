- **`Refinement.merge` also warns where a tie sets the value it merged.** The other branch changed a
  parameter that the preferred side ties to others. The next call wrote the tie's value over it
  without a word. The Python warning now names the path. The merged model is the same as before.
