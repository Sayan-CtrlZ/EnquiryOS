import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { CatalogProductRow } from "../types/enquiry";

interface CatalogDrawerProps {
  products: CatalogProductRow[];
}

export function CatalogDrawer({ products }: CatalogDrawerProps) {
  return (
    <section className="rounded-xl border">
      <Accordion type="single" collapsible>
        <AccordionItem value="catalog" className="border-b-0">
          <AccordionTrigger className="px-4 py-3 text-xs font-semibold tracking-wide uppercase hover:no-underline">
            <span>Product Catalog ({products.length} rows)</span>
          </AccordionTrigger>
          <AccordionContent className="pb-0">
            <div className="border-t">
              <Table className="text-xs">
                <TableHeader className="bg-muted/40">
                  <TableRow className="hover:bg-transparent">
                    <TableHead className="h-8 px-3 text-muted-foreground">SKU</TableHead>
                    <TableHead className="h-8 px-3 text-muted-foreground">Product</TableHead>
                    <TableHead className="h-8 px-3 text-muted-foreground">Colour</TableHead>
                    <TableHead className="h-8 px-3 text-muted-foreground">Material</TableHead>
                    <TableHead className="h-8 px-3 text-right text-muted-foreground">GSM</TableHead>
                    <TableHead className="h-8 px-3 text-muted-foreground">Size</TableHead>
                    <TableHead className="h-8 px-3 text-right text-muted-foreground">Stock</TableHead>
                    <TableHead className="h-8 px-3 text-right text-muted-foreground">Unit Rate</TableHead>
                    <TableHead className="h-8 px-3 text-muted-foreground">Rate Ver.</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {products.map((row) => (
                    <TableRow key={`${row.sku}-${row.size}`}>
                      <TableCell className="font-mono-tabular px-3 py-1.5 font-medium text-foreground">
                        {row.sku}
                      </TableCell>
                      <TableCell className="px-3 py-1.5 text-foreground">
                        {row.product_name}
                      </TableCell>
                      <TableCell className="px-3 py-1.5 text-muted-foreground">
                        {row.colour}
                      </TableCell>
                      <TableCell className="px-3 py-1.5 text-muted-foreground">
                        {row.material}
                      </TableCell>
                      <TableCell className="font-mono-tabular px-3 py-1.5 text-right text-muted-foreground">
                        {row.gsm}
                      </TableCell>
                      <TableCell className="font-mono-tabular px-3 py-1.5 font-medium text-foreground">
                        {row.size}
                      </TableCell>
                      <TableCell className="font-mono-tabular px-3 py-1.5 text-right text-muted-foreground">
                        {row.available_units}
                      </TableCell>
                      <TableCell className="font-mono-tabular px-3 py-1.5 text-right text-foreground">
                        {row.currency} {row.unit_rate}
                      </TableCell>
                      <TableCell className="font-mono-tabular px-3 py-1.5 text-muted-foreground">
                        {row.rate_version}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
    </section>
  );
}
