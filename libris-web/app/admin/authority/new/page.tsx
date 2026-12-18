import Link from "next/link";
import { AuthorityBack } from "@/components/admin/authorities/AgentUI";
import { agentTypes, authorityPath } from "@/lib/authorities/admin";

export default function NewAuthorityPage() {
  return <main className="space-y-5">
    <AuthorityBack />
    <h1 className="text-2xl font-semibold">Nova autoridade</h1>
    <ul className="grid gap-4 sm:grid-cols-2">
      {Object.entries(agentTypes).map(([type, config]) => <li key={type}>
        <Link href={authorityPath + "/new/" + type} className="block h-full space-y-2 rounded-xl border border-default p-5 hover:underline">
          <h2 className="text-lg font-semibold">{config.label}</h2>
          <p>{config.description}</p>
        </Link>
      </li>)}
    </ul>
  </main>;
}
