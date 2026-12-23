import { Skeleton } from "@/components/ui/skeleton";
import type { ActiveWorkspaceView } from "../services/workspaceCache";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const RANGE_FOUR = [0, 1, 2, 3];
const RANGE_FIVE = [0, 1, 2, 3, 4];
const RANGE_SIX = [0, 1, 2, 3, 4, 5];
const RANGE_SEVEN = [0, 1, 2, 3, 4, 5, 6];

export function OverviewQueueSkeleton({ count = 4 }: { count?: number }) {
  const rows = Array.from({ length: count }, (_, idx) => idx);
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Loading enquiry queue">
      {rows.map((idx) => (
        <div key={idx} className="rounded-xl border p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Skeleton className="h-4 w-48" />
              <Skeleton className="h-5 w-24 rounded-full" />
            </div>
            <Skeleton className="h-3.5 w-20" />
          </div>
          <Skeleton className="mt-2.5 h-3.5 w-3/4" />
          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
            <Skeleton className="h-3 w-64" />
            <Skeleton className="h-3 w-24" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function OverviewBootSkeleton() {
  return (
    <div
      className="flex w-full flex-1 flex-col gap-6 p-4 sm:p-6 lg:p-8"
      aria-busy="true"
      aria-label="Loading Daily Operations Overview"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-2">
          <Skeleton className="h-5 w-52" />
          <Skeleton className="h-3.5 w-80 max-w-full" />
        </div>
        <Skeleton className="h-8 w-22 rounded-md" />
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {RANGE_SIX.map((idx) => (
          <div key={idx} className="flex flex-col justify-between rounded-xl border p-4">
            <div className="flex items-center justify-between">
              <Skeleton className="h-3.5 w-20" />
              <Skeleton className="h-3.5 w-3.5 rounded-full" />
            </div>
            <Skeleton className="mt-2 h-8 w-12" />
            <Skeleton className="mt-2 h-3 w-24" />
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border bg-muted/20 p-4 sm:grid-cols-2 lg:grid-cols-5">
        {RANGE_FIVE.map((idx) => (
          <div key={idx} className="space-y-1.5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-9 w-full rounded-lg" />
          </div>
        ))}
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Skeleton className="h-3.5 w-60" />
          <Skeleton className="h-3.5 w-24" />
        </div>
        <OverviewQueueSkeleton count={4} />
      </div>
    </div>
  );
}

export function PipelineSkeleton({ viewMode }: { viewMode: "table" | "board" }) {
  if (viewMode === "board") {
    return (
      <div
        className="grid grid-cols-1 gap-3 md:grid-cols-3 xl:grid-cols-7"
        aria-busy="true"
        aria-label="Loading pipeline stages"
      >
        {RANGE_SEVEN.map((col) => (
          <div key={col} className="space-y-2 rounded-xl border bg-muted/20 p-3">
            <div className="flex items-center justify-between">
              <Skeleton className="h-3.5 w-16" />
              <Skeleton className="h-5 w-7 rounded-full" />
            </div>
            <div className="space-y-2">
              <div className="rounded-lg border bg-background p-2.5">
                <Skeleton className="h-3.5 w-28" />
                <Skeleton className="mt-1.5 h-3 w-20" />
              </div>
              {col % 2 === 0 ? (
                <div className="rounded-lg border bg-background p-2.5">
                  <Skeleton className="h-3.5 w-24" />
                  <Skeleton className="mt-1.5 h-3 w-16" />
                </div>
              ) : null}
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div
      className="overflow-x-auto rounded-xl border"
      aria-busy="true"
      aria-label="Loading enquiry pipeline table"
    >
      <Table className="text-xs">
        <TableHeader className="bg-muted/40">
          <TableRow>
            <TableHead className="px-3">Enquiry</TableHead>
            <TableHead className="px-3">Stage</TableHead>
            <TableHead className="px-3">Owner</TableHead>
            <TableHead className="px-3">Age</TableHead>
            <TableHead className="px-3">Deadline</TableHead>
            <TableHead className="px-3">Next Action / Reason</TableHead>
            <TableHead className="px-3">Move Stage</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {RANGE_FIVE.map((row) => (
            <TableRow key={row}>
              <TableCell className="space-y-1.5 px-3 py-3">
                <Skeleton className="h-3.5 w-40" />
                <Skeleton className="h-3 w-28" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-5 w-20 rounded-full" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-3.5 w-24" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-3.5 w-8" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-3.5 w-20" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-3.5 w-48" />
              </TableCell>
              <TableCell className="px-3">
                <Skeleton className="h-8 w-32 rounded-md" />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

export function TicketQueueSkeleton({ count = 4 }: { count?: number }) {
  const rows = Array.from({ length: count }, (_, idx) => idx);
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Loading ticket queue">
      {rows.map((idx) => (
        <div key={idx} className="rounded-xl border p-3.5">
          <div className="flex items-center justify-between gap-2">
            <Skeleton className="h-4 w-44" />
            <Skeleton className="h-5 w-20 rounded-full" />
          </div>
          <Skeleton className="mt-2 h-3 w-5/6" />
          <div className="mt-2.5 flex items-center justify-between gap-2">
            <Skeleton className="h-3 w-36" />
            <Skeleton className="h-3 w-16" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function TicketDetailSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading ticket detail">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Skeleton className="h-5 w-44" />
            <Skeleton className="h-5 w-20 rounded-full" />
            <Skeleton className="h-3.5 w-12" />
          </div>
          <Skeleton className="h-3.5 w-72 max-w-full" />
        </div>
        <div className="flex gap-2">
          <Skeleton className="h-8 w-24 rounded-md" />
          <Skeleton className="h-8 w-28 rounded-md" />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border bg-muted/15 p-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Skeleton className="h-3.5 w-36" />
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-3 w-44" />
        </div>
        <div className="space-y-2">
          <Skeleton className="h-3.5 w-48" />
          <Skeleton className="h-3 w-52" />
        </div>
      </div>

      <div className="space-y-2.5 rounded-xl border p-4">
        <Skeleton className="h-3.5 w-40" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
      </div>

      <div className="grid grid-cols-1 gap-3 border-t pt-5 sm:grid-cols-2">
        {RANGE_FOUR.map((idx) => (
          <div key={idx} className="space-y-1.5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-9 w-full rounded-lg" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function ProductsQuotesCatalogSkeleton() {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading catalogue">
      {[0, 1].map((card) => (
        <div key={card} className="rounded-xl border p-3.5">
          <div className="flex items-center justify-between gap-2">
            <Skeleton className="h-4 w-64 max-w-full" />
            <Skeleton className="h-6 w-24 rounded-md" />
          </div>
          <div className="mt-3 space-y-2 rounded border p-2.5">
            <Skeleton className="h-3.5 w-full" />
            <Skeleton className="h-3.5 w-5/6" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ProductsQuotesDetailSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading quote revisions">
      <div className="flex flex-wrap gap-2">
        {RANGE_FOUR.map((idx) => (
          <Skeleton key={idx} className="h-7 w-36 rounded-md" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {[0, 1].map((card) => (
          <div key={card} className="space-y-3 rounded-xl border p-4">
            <div className="flex items-center justify-between border-b pb-2">
              <div className="space-y-1.5">
                <Skeleton className="h-4 w-24" />
                <Skeleton className="h-3 w-36" />
              </div>
              <Skeleton className="h-5 w-16 rounded-full" />
            </div>
            <Skeleton className="h-6 w-28" />
            <div className="space-y-1.5">
              <Skeleton className="h-7 w-full rounded" />
              <Skeleton className="h-7 w-full rounded" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function KnowledgeDocsSkeleton() {
  return (
    <div className="space-y-2.5" aria-busy="true" aria-label="Loading indexed documents">
      {[0, 1].map((idx) => (
        <div key={idx} className="space-y-2 rounded-xl border p-3.5">
          <div className="flex items-center justify-between gap-2">
            <Skeleton className="h-4 w-48" />
            <Skeleton className="h-5 w-20 rounded-full" />
          </div>
          <Skeleton className="h-3 w-56" />
        </div>
      ))}
    </div>
  );
}

export function KnowledgeSearchSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Searching knowledge base">
      <div className="space-y-3 rounded-xl border bg-muted/20 p-5">
        <div className="flex items-center justify-between gap-2">
          <Skeleton className="h-5 w-24 rounded-full" />
          <Skeleton className="h-3.5 w-48" />
        </div>
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-11/12" />
        <Skeleton className="h-4 w-2/3" />
      </div>
      <div className="space-y-2.5">
        <Skeleton className="h-3.5 w-44" />
        {[0, 1, 2].map((idx) => (
          <div key={idx} className="space-y-2 rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <Skeleton className="h-3.5 w-48" />
              <Skeleton className="h-3.5 w-28" />
            </div>
            <Skeleton className="h-3.5 w-5/6" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function GovernanceLeftSkeleton() {
  return (
    <div className="space-y-5" aria-busy="true" aria-label="Loading workspace governance">
      <div className="space-y-2 border-t pt-5">
        <Skeleton className="h-3.5 w-36" />
        {[0, 1, 2].map((idx) => (
          <div key={idx} className="space-y-2 rounded-xl border p-3.5">
            <div className="flex items-center justify-between gap-2">
              <Skeleton className="h-4 w-36" />
              <Skeleton className="h-5 w-16 rounded-full" />
            </div>
            <Skeleton className="h-3 w-48" />
          </div>
        ))}
      </div>
      <div className="space-y-2 border-t pt-5">
        <Skeleton className="h-3.5 w-44" />
        <div className="space-y-2 rounded-xl border p-3">
          {RANGE_FOUR.map((idx) => (
            <Skeleton key={idx} className="h-4 w-full" />
          ))}
        </div>
      </div>
    </div>
  );
}

export function GovernanceAuditSkeleton() {
  return (
    <>
      {RANGE_FIVE.map((idx) => (
        <TableRow key={idx}>
          <TableCell className="px-3 py-3">
            <Skeleton className="h-3.5 w-20" />
          </TableCell>
          <TableCell className="px-3">
            <Skeleton className="h-3.5 w-36" />
          </TableCell>
          <TableCell className="px-3">
            <Skeleton className="h-3.5 w-20" />
          </TableCell>
          <TableCell className="px-3">
            <Skeleton className="h-3.5 w-64" />
          </TableCell>
        </TableRow>
      ))}
    </>
  );
}

export function PrototypeResultSkeleton() {
  return (
    <div className="flex flex-1 flex-col gap-6" aria-busy="true" aria-label="Processing enquiry">
      <div className="space-y-3 border-b pb-5">
        <div className="flex items-center justify-between gap-2">
          <Skeleton className="h-6 w-32 rounded-full" />
          <Skeleton className="h-3.5 w-44" />
        </div>
        <Skeleton className="h-14 w-full rounded-lg" />
      </div>
      <div className="grid grid-cols-1 gap-3 border-b pb-6 sm:grid-cols-2">
        {RANGE_SIX.map((idx) => (
          <div key={idx} className="space-y-1.5">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-9 w-full rounded-lg" />
          </div>
        ))}
      </div>
      <div className="space-y-3 rounded-xl border p-4">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-8 w-32" />
        <Skeleton className="h-16 w-full rounded" />
      </div>
    </div>
  );
}

export function WorkspaceBootSkeleton({ view }: { view: ActiveWorkspaceView }) {
  if (view === "pipeline") {
    return (
      <div className="flex w-full flex-1 flex-col gap-5 p-4 sm:p-6 lg:p-8" aria-busy="true">
        <div className="flex items-center justify-between gap-3">
          <div className="space-y-2">
            <Skeleton className="h-5 w-36" />
            <Skeleton className="h-3.5 w-72 max-w-full" />
          </div>
          <Skeleton className="h-8 w-40 rounded-md" />
        </div>
        <PipelineSkeleton viewMode="table" />
      </div>
    );
  }
  if (view === "tickets") {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-4 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-44" />
          <Skeleton className="h-32 w-full rounded-xl" />
          <TicketQueueSkeleton count={3} />
        </section>
        <section className="p-5 lg:col-span-7 lg:p-8">
          <TicketDetailSkeleton />
        </section>
      </div>
    );
  }
  if (view === "products") {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-5 border-b p-5 lg:col-span-6 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-52" />
          <ProductsQuotesCatalogSkeleton />
        </section>
        <section className="space-y-5 p-5 lg:col-span-6 lg:p-8">
          <Skeleton className="h-5 w-56" />
          <ProductsQuotesDetailSkeleton />
        </section>
      </div>
    );
  }
  if (view === "knowledge") {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-5 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <KnowledgeDocsSkeleton />
        </section>
        <section className="space-y-5 p-5 lg:col-span-7 lg:p-8">
          <Skeleton className="h-10 w-full rounded-lg" />
          <KnowledgeSearchSkeleton />
        </section>
      </div>
    );
  }
  if (view === "quality" || view === "intent" || view === "scale" || view === "pilot") {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-5 border-b p-5 lg:col-span-4 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-36 w-full rounded-xl" />
          <Skeleton className="h-52 w-full rounded-xl" />
          <div className="space-y-2">
            {RANGE_FOUR.map((idx) => (
              <Skeleton key={idx} className="h-16 w-full rounded-xl" />
            ))}
          </div>
        </section>
        <section className="space-y-5 p-5 lg:col-span-8 lg:p-8">
          <Skeleton className="h-24 w-full rounded-xl" />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {RANGE_FOUR.map((idx) => (
              <Skeleton key={idx} className="h-20 w-full rounded-xl" />
            ))}
          </div>
          <Skeleton className="h-44 w-full rounded-xl" />
          <Skeleton className="h-44 w-full rounded-xl" />
        </section>
      </div>
    );
  }
  if (view === "governance") {
    return (
      <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12" aria-busy="true">
        <section className="space-y-5 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <GovernanceLeftSkeleton />
        </section>
        <section className="space-y-4 p-5 lg:col-span-7 lg:p-8">
          <Skeleton className="h-5 w-48" />
          <div className="overflow-x-auto rounded-xl border">
            <Table className="text-xs">
              <TableBody>
                <GovernanceAuditSkeleton />
              </TableBody>
            </Table>
          </div>
        </section>
      </div>
    );
  }
  return <OverviewBootSkeleton />;
}
