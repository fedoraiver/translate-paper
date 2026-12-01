# Zotero subject collections

Apply this route when paper delivery to Zotero is in scope or the user asks to
classify a paper already in Zotero.

1. Run `zotero_ingest.py targets` for the live writable collection paths.
   Honor a subject collection the user specifies. Otherwise use the paper's
   main contribution, title and abstract to choose the most specific matching
   collection in the intended library. Use a broader subject when it is the
   clearest verified fit. Clarify an unresolved library or subject if no
   existing collection fits. Record the exact canonical ID and leaf name.
2. In the personal library, look under **研究领域**. Under
   **计算机图形学与角色动画**, use **渲染与光传输** for lighting, sampling,
   shading and rendering, **几何处理与三维重建** for mesh, vectorization and
   reconstruction, and **角色动画与物理仿真** for motion, deformation and
   simulation. Use the broad graphics collection for general texts. Use the
   live paths for other fields. **未读论文** and **书籍** are independent
   memberships that can coexist with a subject. Preserve existing memberships
   and honor explicit collection restrictions.
3. Use the subject collection as the new paper's `ingest --target-id`. For a
   retained paper parent, add a missing subject before taking a fresh
   `attach` or `attach-source` baseline. If a receipt is already active,
   recover under its recorded destination first, then add the subject as a
   separate membership change. A chapter follows its book's existing destination.
4. Use `verify --parent-key <key> --target-id <subject-id>` with the accepted
   files and read back the exact parent's membership and stored bytes before
   declaring delivery complete. Keep local acceptance and Zotero classification
   distinct when library writes are pending. Record the actual category path
   and parent key with delivery evidence.

## Add a membership to an existing parent

```powershell
uv run --script <skill-dir>\scripts\zotero_ingest.py classify `
  --parent-key <PAPER_KEY> --target-id user:0/collections/<COLLECTION_KEY> `
  --target-name "<collection name>"
```

This previews the exact change. Add `--yes-classify` for authorized execution
after checking the preview. Repeat `--parent-key` for several identified
parents going into the same collection. The command updates parent membership
additively, preserves its other collections and verifies the live result.
Rerunning a completed change requires only reads. Use the same command for an
explicit reading-queue membership when needed.
