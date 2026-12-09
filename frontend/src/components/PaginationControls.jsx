import { ChevronLeft, ChevronRight } from "lucide-react";

export default function PaginationControls({ pagination, onPageChange, label = "items" }) {
  if (!pagination || pagination.total_pages <= 1) {
    return pagination ? (
      <p className="text-xs text-slate-700">
        Showing {pagination.total} {label}
      </p>
    ) : null;
  }

  const { page, total_pages, total } = pagination;

  return (
    <nav
      aria-label={`Pagination for ${label}`}
      className="flex flex-wrap items-center justify-between gap-3 pt-2 text-xs text-slate-700"
    >
      <span>
        Page <strong>{page}</strong> of <strong>{total_pages}</strong> ({total} total {label})
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <ChevronLeft className="w-4 h-4" aria-hidden="true" />
          Previous
        </button>
        <button
          type="button"
          disabled={page >= total_pages}
          onClick={() => onPageChange(page + 1)}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          Next
          <ChevronRight className="w-4 h-4" aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
