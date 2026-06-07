import { useEffect, useState } from "react";

import { buildMerkleTree, type MerkleTreeResult } from "../lib/integrity";
import type { RunReceipt } from "../lib/portal-api";

export function MerkleTreePanel({ receipt }: { receipt: RunReceipt }) {
  const [tree, setTree] = useState<MerkleTreeResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const result = await buildMerkleTree(receipt.steps ?? [], receipt.merkle_root);
      if (!cancelled) setTree(result);
    })();
    return () => {
      cancelled = true;
    };
  }, [receipt]);

  if (!tree?.root) {
    return (
      <section className="panel">
        <h2>Merkle tree</h2>
        <p className="muted">No step hashes to build a tree.</p>
      </section>
    );
  }

  const displayLevels = [...tree.levels].reverse();
  const v = receipt.verification;

  return (
    <section className="panel">
      <h2>Merkle tree</h2>
      <p className="muted">
        Step hashes are paired bottom-up (odd counts duplicate the last leaf). Root must match
        the stored value and KMS signature.
      </p>

      <div className="merkle-tree">
        {displayLevels.map((row, rowIdx) => (
          <div key={rowIdx} className="merkle-level">
            {row.map((node) => (
              <div
                key={node.id}
                className={[
                  "merkle-node",
                  node.isLeaf ? "leaf" : "internal",
                  node.isDuplicate ? "dup" : "",
                  node.isLeaf && v?.hashes_ok !== false ? "ok" : "",
                  node.label === "root" && v?.merkle_ok === false ? "bad" : "",
                  node.label === "root" && v?.merkle_ok !== false ? "root-ok" : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
                title={node.hash}
              >
                <div className="merkle-label">{node.label}</div>
                <div className="merkle-hash">{node.hash.slice(0, 10)}…</div>
              </div>
            ))}
          </div>
        ))}
      </div>

      {v?.merkle_ok === false && tree.computedRoot && (
        <p className="error small">
          Recomputed root {tree.computedRoot.slice(0, 16)}… ≠ stored{" "}
          {receipt.merkle_root?.slice(0, 16)}…
        </p>
      )}
      {v?.computed_merkle_root && v.computed_merkle_root !== receipt.merkle_root && (
        <p className="muted small">
          Server computed: {v.computed_merkle_root.slice(0, 24)}…
        </p>
      )}
    </section>
  );
}
