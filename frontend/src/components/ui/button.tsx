import { Slot } from "@radix-ui/react-slot";
import type { ComponentProps } from "react";
import {
  buttonVariants,
  type ButtonVariantProps,
} from "@/components/ui/button-variants";
import { cn } from "@/lib/utils";

export interface ButtonProps extends ComponentProps<"button">, ButtonVariantProps {
  /** Render as the child element (e.g. react-router Link). */
  asChild?: boolean;
}

function Button({
  className,
  variant,
  size,
  asChild = false,
  type = "button",
  ...props
}: ButtonProps) {
  const Component = asChild ? Slot : "button";

  return (
    <Component
      data-slot="button"
      className={cn(buttonVariants({ variant, size }), className)}
      {...(asChild ? {} : { type })}
      {...props}
    />
  );
}

export { Button };
