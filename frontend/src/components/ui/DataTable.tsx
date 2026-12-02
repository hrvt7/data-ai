"use client";

import Link from "next/link";
import { ArrowDown, ArrowUp } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  render: (row: T) => ReactNode;
  /** Value used for sorting; columns without it are not sortable. */
  sortValue?: (row: T) => number | string | null;
  className?: string;
  /** Hide on narrow screens. */
  hideBelow?: "sm" | "md" | "lg";
}

const hide = { sm: "hidden sm:table-cell", md: "hidden md:table-cell", lg: "hidden lg:table-cell" };

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  rowHref,
  initialSort,
  caption,
  footer,
  pageSize,
  rowClassName,
}: {
  rows: readonly T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  rowHref?: (row: T) => string;
  initialSort?: { key: string; dir: "asc" | "desc" };
  caption?: string;
  footer?: ReactNode;
  /** Show this many rows first, with a button for more (long lists). */
  pageSize?: number;
  /** Extra classes per row, e.g. to mark the problem row. */
  rowClassName?: (row: T) => string;
}) {
  const [sort, setSort] = useState(initialSort);
  const [shown, setShown] = useState(pageSize ?? Infinity);
  const sorted = useMemo(() => {
    const column = columns.find((c) => c.key === sort?.key);
    if (!sort || !column?.sortValue) return rows;
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const x = column.sortValue!(a);
      const y = column.sortValue!(b);
      if (x === y) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      return (x < y ? -1 : 1) * factor;
    });
  }, [rows, columns, sort]);

  return (
    <div className="-mx-5 overflow-x-auto sm:mx-0">
      <table className="w-full border-collapse text-[13px] sm:min-w-[560px]">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-line-strong">
            {columns.map((c) => {
              const active = sort?.key === c.key;
              const label = (
                <span className={`inline-flex items-center gap-1 ${c.align === "right" ? "flex-row-reverse" : ""}`}>
                  {c.header}
                  {active && (sort!.dir === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}
                </span>
              );
              return (
                <th
                  key={c.key}
                  scope="col"
                  aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined}
                  className={`whitespace-nowrap px-3 py-2 text-[11.5px] font-medium text-ink-2 first:pl-5 last:pr-5 sm:first:pl-0 sm:last:pr-0 ${
                    c.align === "right" ? "text-right" : "text-left"
                  } ${c.hideBelow ? hide[c.hideBelow] : ""}`}
                >
                  {c.sortValue ? (
                    <button
                      type="button"
                      className="hover:text-ink"
                      onClick={() =>
                        setSort({
                          key: c.key,
                          dir: active && sort!.dir === "desc" ? "asc" : "desc",
                        })
                      }
                    >
                      {label}
                    </button>
                  ) : (
                    label
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.slice(0, shown).map((row) => {
            const href = rowHref?.(row);
            return (
              <tr key={rowKey(row)} className={`border-b border-line transition-colors hover:bg-paper ${rowClassName?.(row) ?? ""}`}>
                {columns.map((c, i) => (
                  <td
                    key={c.key}
                    className={`px-3 py-3 align-middle first:pl-5 last:pr-5 sm:first:pl-0 sm:last:pr-0 ${c.align === "right" ? "num whitespace-nowrap text-right" : ""} ${
                      c.hideBelow ? hide[c.hideBelow] : ""
                    } ${c.className ?? ""}`}
                  >
                    {href && i === 0 ? (
                      <Link href={href} className="font-medium text-ink underline-offset-2 hover:text-accent hover:underline">
                        {c.render(row)}
                      </Link>
                    ) : (
                      c.render(row)
                    )}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
        {footer && <tfoot>{footer}</tfoot>}
      </table>
      {sorted.length > shown && (
        <div className="flex items-center justify-between gap-3 px-5 py-3 text-[12.5px] text-muted sm:px-0">
          <span className="num">{shown.toLocaleString("hu-HU", { useGrouping: "always" } as Intl.NumberFormatOptions)} / {sorted.length.toLocaleString("hu-HU", { useGrouping: "always" } as Intl.NumberFormatOptions)} sor</span>
          <button type="button" onClick={() => setShown((n) => n + (pageSize ?? 50))}
            className="rounded-full border border-line-strong bg-panel px-3.5 py-1.5 text-ink-2 hover:text-ink">
            További {Math.min(pageSize ?? 50, sorted.length - shown)} sor
          </button>
        </div>
      )}
    </div>
  );
}
