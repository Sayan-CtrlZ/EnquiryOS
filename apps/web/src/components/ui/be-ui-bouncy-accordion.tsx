import { useState } from "react";
import { Accordion } from "radix-ui";
import { ChevronDown } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";

// Grouping and spring timings adapted from BeUI Bouncy Accordion by @starc007.
// https://21st.dev/@starc007/components/be-ui-bouncy-accordion
interface BouncyAccordionProps {
  items: readonly { id: string; question: string; answer: string }[];
  defaultValue?: string;
}

export function BouncyAccordion({ items, defaultValue = "" }: BouncyAccordionProps) {
  const [value, setValue] = useState(defaultValue);
  const reduce = useReducedMotion();
  const spring = (duration: number, bounce: number) =>
    reduce ? { duration: 0 } : { type: "spring" as const, duration, bounce };

  return (
    <Accordion.Root type="single" collapsible value={value} onValueChange={setValue}>
      {items.map(({ id, question, answer }, index) => {
        const open = value === id;
        const afterOpen = items[index - 1]?.id === value;
        const beforeOpen = items[index + 1]?.id === value;
        const top = open || afterOpen || index === 0 ? 22 : 0;
        const bottom = open || beforeOpen || index === items.length - 1 ? 22 : 0;

        return (
          <Accordion.Item key={id} value={id} asChild>
            <motion.div
              initial={false}
              animate={{
                marginTop: index > 0 && (open || afterOpen) ? 12 : 0,
                borderTopLeftRadius: top,
                borderTopRightRadius: top,
                borderBottomLeftRadius: bottom,
                borderBottomRightRadius: bottom,
              }}
              transition={spring(0.5, 0.16)}
              className="overflow-hidden bg-[#050505]/95 shadow-[inset_0_1px_0_#ffffff12] backdrop-blur-xl motion-safe:transition-[background-color,box-shadow] motion-safe:duration-300 data-[state=closed]:hover:bg-[#0c0c0c] data-[state=open]:bg-[#151515]/95 data-[state=open]:shadow-[inset_0_1px_1px_#ffffff2b,inset_0_-1px_1px_#ffffff0f,0_12px_32px_#0006]"
            >
              <Accordion.Header>
                <Accordion.Trigger className="flex min-h-15 w-full items-center justify-between gap-4 px-5 py-4 text-left text-[15px] font-medium text-white outline-none focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-white/80">
                  {question}
                  <motion.span
                    aria-hidden="true"
                    initial={false}
                    animate={{ rotate: open ? 180 : 0 }}
                    transition={spring(0.4, 0.14)}
                    className="grid size-7 shrink-0 place-items-center rounded-full bg-white/5 text-zinc-300"
                  >
                    <ChevronDown size={16} />
                  </motion.span>
                </Accordion.Trigger>
              </Accordion.Header>
              <Accordion.Content forceMount aria-hidden={!open}>
                <motion.div
                  initial={false}
                  animate={{ height: open ? "auto" : 0 }}
                  transition={spring(0.5, 0.12)}
                  className="overflow-hidden"
                >
                  <motion.p
                    initial={false}
                    animate={{ opacity: open ? 1 : 0 }}
                    transition={{ duration: reduce ? 0 : open ? 0.26 : 0.14, ease: "easeOut" }}
                    className="px-5 pb-6 text-sm leading-6 text-zinc-300 sm:pr-16"
                  >
                    {answer}
                  </motion.p>
                </motion.div>
              </Accordion.Content>
            </motion.div>
          </Accordion.Item>
        );
      })}
    </Accordion.Root>
  );
}
