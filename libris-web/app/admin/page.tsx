import Link from "next/link";

const catalogingByStatus = [
  { label: "Abertas", count: 12, color: "bg-sky-500" },
  { label: "Em revisão", count: 7, color: "bg-amber-500" },
  { label: "Validadas", count: 9, color: "bg-violet-500" },
  { label: "Publicadas", count: 20, color: "bg-emerald-500" },
];

const totalStarted = catalogingByStatus.reduce((total, { count }) => total + count, 0);

export default function Admin() {
  return (
    <main className="p-4 sm:p-6">
      <Link href="admin/workspaces">
        <section
        aria-labelledby="my-cataloging-title"
        className="max-w-lg rounded-2xl border border-gray-200 bg-white p-5 shadow-sm sm:p-6 dark:border-gray-800 dark:bg-gray-900"
      >
        <h1 id="my-cataloging-title" className="text-lg font-semibold text-gray-900 dark:text-white">
          Minhas catalogações
        </h1>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">Dados fictícios</p>

        <p className="my-5 flex flex-wrap items-baseline gap-x-2">
          <span className="text-4xl font-semibold tracking-tight text-gray-900 tabular-nums dark:text-white">
            {totalStarted}
          </span>
          <span className="text-sm text-gray-600 dark:text-gray-400">catalogações iniciadas</span>
        </p>

        <ul role="list" className="space-y-4 border-t border-gray-200 pt-5 dark:border-gray-800">
          {catalogingByStatus.map(({ label, count, color }) => (
            <li key={label}>
              <div className="mb-2 flex justify-between gap-3 text-sm font-medium text-gray-700 dark:text-gray-200">
                <span>{label}</span>
                <span className="tabular-nums">{count}</span>
              </div>
              <div aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-gray-100 dark:bg-gray-800">
                <div
                  className={`h-full rounded-full ${color}`}
                  style={{ width: `${(count / totalStarted) * 100}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      </section>
      </Link>
    
    </main>
  );
}
