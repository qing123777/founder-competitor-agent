// PROTOTYPE (throwaway, branch prototype-11-13). Mounts the variants on #/prototype/proposal and
// #/prototype/progress, picked by ?variant= in the hash. Remove from main once a variant wins.
import { PROGRESS_VARIANTS } from "./ProgressVariants";
import { PROPOSAL_VARIANTS } from "./ProposalVariants";
import { PrototypeSwitcher } from "./PrototypeSwitcher";
import "./prototype.css";

export const isPrototypeHash = (hash: string) => hash.startsWith("#/prototype/");

export function PrototypeRoute({ hash }: { hash: string }) {
  const [path, query = ""] = hash.split("?");
  const variants = path === "#/prototype/progress" ? PROGRESS_VARIANTS : PROPOSAL_VARIANTS;
  const key = new URLSearchParams(query).get("variant") ?? "A";
  const v = variants.find((x) => x.key === key) ?? variants[0];
  return (
    <>
      {/* key remounts the variant so its clock and list state start fresh */}
      <v.Component key={`${path}-${v.key}`} />
      <PrototypeSwitcher variants={variants} current={v.key} />
    </>
  );
}
