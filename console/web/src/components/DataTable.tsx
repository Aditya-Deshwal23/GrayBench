// DataTable (TanStack Table v9): sticky header, sortable columns, a filter row, pagination above
// 50 rows, dense/comfortable rows (26/32 px, Switchyard), monospace right-aligned numbers with units
// in headers, an optional row action (Enter or click), "Copy as CSV" of exactly what is shown.
import { SortAscIcon, SortDescIcon } from "@primer/octicons-react";
import {
  columnFilteringFeature,
  createColumnHelper,
  createFilteredRowModel,
  createPaginatedRowModel,
  createSortedRowModel,
  filterFn_includesString,
  rowPaginationFeature,
  rowSortingFeature,
  sortFn_alphanumeric,
  tableFeatures,
  useTable,
} from "@tanstack/react-table";
import { useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { PAGE_SIZE } from "../lib/constants";
import { toCsv } from "../lib/csv";
import { copyText } from "./CopyCommand";
import { EmptyView } from "./StateView";
import { Tooltip } from "./Tooltip";

export type CellValue = string | number | boolean | null;

export interface ColumnSpec<T> {
  id: string;
  header: string;
  /** Unit shown in the header, e.g. "ms" → "p99 (ms)". Never repeated in cells. */
  unit?: string;
  numeric?: boolean;
  wrap?: boolean;
  /** The value used for sorting, filtering and CSV. */
  value: (row: T) => CellValue;
  /** Optional rich cell; defaults to the formatted value. */
  render?: (row: T) => ReactNode;
  /** Why a value is missing ("—" with this reason in a tooltip; partial state). */
  reason?: (row: T) => string | null | undefined;
}

const features = tableFeatures({
  rowSortingFeature,
  columnFilteringFeature,
  rowPaginationFeature,
  sortedRowModel: createSortedRowModel(),
  filteredRowModel: createFilteredRowModel(),
  paginatedRowModel: createPaginatedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric },
  filterFns: { includesString: filterFn_includesString },
});

function headerText<T>(spec: ColumnSpec<T>): string {
  return spec.unit ? `${spec.header} (${spec.unit})` : spec.header;
}

export function formatCell(value: CellValue): string {
  if (value === null) return "—";
  if (typeof value === "boolean") return value ? "yes" : "no";
  return String(value);
}

export function DataTable<T extends object>({
  caption,
  columns,
  rows,
  rowId,
  onOpen,
  empty,
  pill,
}: {
  caption: string;
  columns: readonly ColumnSpec<T>[];
  rows: readonly T[];
  rowId: (row: T, index: number) => string;
  onOpen?: (row: T) => void;
  empty: { sentence: string; command?: string };
  pill?: ReactNode;
}) {
  const [density, setDensity] = useState<"dense" | "comfortable">("dense");
  const [copied, setCopied] = useState("");
  const bodyRef = useRef<HTMLTableSectionElement>(null);
  const filterId = useId();
  const data = useMemo(() => [...rows], [rows]);
  const defs = useMemo(() => {
    const helper = createColumnHelper<typeof features, T>();
    return helper.columns(
      columns.map((spec) =>
        helper.accessor((row: T) => spec.value(row), {
          id: spec.id,
          header: headerText(spec),
          filterFn: "includesString",
          sortFn: "alphanumeric",
          sortUndefined: "last",
        }),
      ),
    );
  }, [columns]);
  const table = useTable({
    features,
    columns: defs,
    data,
    getRowId: (row: T, index: number) => rowId(row, index),
    initialState: { pagination: { pageIndex: 0, pageSize: PAGE_SIZE } },
  });

  const visible = table.getRowModel().rows;
  const total = table.getFilteredRowModel().rows.length;
  const paged = rows.length > PAGE_SIZE;

  const copyCsv = () => {
    const header = columns.map(headerText);
    const body = visible.map((r) => columns.map((spec) => formatCell(spec.value(r.original))));
    void copyText(toCsv(header, body)).then((ok) =>
      setCopied(ok ? `Copied ${body.length} rows as CSV` : "Copy failed"),
    );
  };

  const onRowKey = (event: KeyboardEvent<HTMLTableRowElement>, row: T) => {
    const current = event.currentTarget;
    if (event.key === "Enter" && onOpen) {
      event.preventDefault();
      onOpen(row);
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const sibling =
        event.key === "ArrowDown" ? current.nextElementSibling : current.previousElementSibling;
      if (sibling instanceof HTMLElement) sibling.focus();
    }
  };

  if (rows.length === 0) {
    return <EmptyView title={caption} sentence={empty.sentence} command={empty.command} />;
  }

  return (
    <div className={density === "comfortable" ? "density-comfortable" : undefined}>
      <div className="table-tools">
        {pill}
        <span className="small muted" aria-live="polite">
          {total === rows.length ? `${rows.length} rows` : `${total} of ${rows.length} rows match`}
        </span>
        <span style={{ flex: 1 }} />
        <button
          type="button"
          className="btn"
          aria-pressed={density === "comfortable"}
          onClick={() => setDensity(density === "dense" ? "comfortable" : "dense")}
        >
          {density === "dense" ? "Comfortable rows" : "Dense rows"}
        </button>
        <button type="button" className="btn" onClick={copyCsv}>
          Copy as CSV
        </button>
        <span role="status" aria-live="polite" className="small muted">
          {copied}
        </span>
      </div>
      <div className="table-scroll">
        <table className="data">
          <caption className="visually-hidden">{caption}</caption>
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header, index) => {
                  const spec = columns[index];
                  const sorted = header.column.getIsSorted();
                  return (
                    <th
                      key={header.id}
                      scope="col"
                      className={spec?.numeric ? "num" : undefined}
                      aria-sort={
                        sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none"
                      }
                    >
                      <button type="button" onClick={header.column.getToggleSortingHandler()}>
                        {spec ? headerText(spec) : header.id}
                        {sorted === "asc" ? <SortAscIcon size={16} aria-hidden="true" /> : null}
                        {sorted === "desc" ? <SortDescIcon size={16} aria-hidden="true" /> : null}
                      </button>
                    </th>
                  );
                })}
              </tr>
            ))}
            <tr className="filter-row">
              {table.getHeaderGroups()[0]?.headers.map((header, index) => {
                const spec = columns[index];
                const value = header.column.getFilterValue();
                return (
                  <th key={`f-${header.id}`} scope="col">
                    <input
                      id={index === 0 ? filterId : undefined}
                      data-table-filter={index === 0 ? "" : undefined}
                      aria-label={`Filter ${spec ? headerText(spec) : header.id}`}
                      value={typeof value === "string" ? value : ""}
                      onChange={(e) => header.column.setFilterValue(e.target.value || undefined)}
                    />
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody ref={bodyRef}>
            {visible.map((row) => (
              <tr
                key={row.id}
                tabIndex={onOpen ? 0 : undefined}
                onClick={onOpen ? () => onOpen(row.original) : undefined}
                onKeyDown={onOpen ? (e) => onRowKey(e, row.original) : undefined}
              >
                {columns.map((spec) => {
                  const value = spec.value(row.original);
                  const reason = spec.reason?.(row.original);
                  const content =
                    value === null && !spec.render ? (
                      reason ? (
                        <Tooltip content={reason}>
                          <button
                            type="button"
                            className="btn btn-quiet"
                            aria-label={`unknown: ${reason}`}
                          >
                            —
                          </button>
                        </Tooltip>
                      ) : (
                        "—"
                      )
                    ) : spec.render ? (
                      spec.render(row.original)
                    ) : (
                      formatCell(value)
                    );
                  const cls = [spec.numeric ? "num" : "", spec.wrap ? "wrap" : ""].join(" ").trim();
                  return (
                    <td key={spec.id} className={cls || undefined}>
                      {content}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {paged ? (
        <div className="pager">
          <button
            type="button"
            className="btn"
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
          >
            Previous
          </button>
          <span>
            Page {table.state.pagination.pageIndex + 1} of {table.getPageCount()}
          </span>
          <button
            type="button"
            className="btn"
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
          >
            Next
          </button>
        </div>
      ) : null}
    </div>
  );
}
