export function CardWorkspace() {
  return (
    <div className="flex flex-col items-center bg-neutral-primary-soft p-6 border border-default rounded shadow-lg">
      <div className="flex flex-col justify-between md:p-4 leading-normal">
        <div className="font-bold text-xl mb-2">Este é um card de teste</div>
        <p className="mb-6 text-body">Autores: John Doe, Jane Smith</p>
        <div>
          <button type="button" 
          className="inline-flex items-center w-auto text-body bg-neutral-secondary-medium box-border border border-default-medium hover:bg-neutral-tertiary-medium hover:text-heading focus:ring-4 focus:ring-neutral-tertiary shadow-xs font-medium leading-5 rounded text-sm px-4 py-2.5 focus:outline-none cursor-pointer">
            Detalhes
            <svg className="w-4 h-4 ms-1.5 rtl:rotate-180 -me-0.5" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="none" viewBox="0 0 24 24"><path stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 12H5m14 0-4 4m4-4-4-4" /></svg>
          </button>
        </div>



      </div>
    </div>
  );
}