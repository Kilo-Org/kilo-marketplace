// The plan's material id is a file stem under the working directory's materials/ directory.
//
// The validator and the materials gate both need the same answer: a path separator would make
// materials/<id>.<ext> name a file outside the directory, and . or .. would name the directory
// itself. Keep the predicate here so neither gate can accept an id the other rejects.

export function materialIdProblem(id) {
  if (typeof id !== 'string' || id.trim() === '') return 'must be a non-empty string';
  if (id.includes('://')) return 'looks like a URL — write the material id, not the URL';
  if (id === '.' || id === '..' || id.includes('/') || id.includes('\\') || id.includes('\0')) {
    return 'is not a safe file name — no /, \\ or NUL, and not . or ..';
  }
  return undefined;
}
