import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Button } from "@/components/ui/button";
import { render } from "@/test/test-utils";

describe("Button", () => {
  it("renders with default variant and triggers click handlers", async () => {
    const handleClick = vi.fn();
    render(<Button onClick={handleClick}>Save changes</Button>);

    const button = screen.getByRole("button", { name: "Save changes" });
    expect(button).toHaveClass("bg-primary");
    button.click();
    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it("applies outline and destructive variants", () => {
    render(
      <div>
        <Button variant="outline">Outline action</Button>
        <Button variant="destructive">Delete record</Button>
      </div>,
    );
    expect(screen.getByRole("button", { name: "Outline action" })).toHaveClass(
      "border-input",
    );
    expect(screen.getByRole("button", { name: "Delete record" })).toHaveClass(
      "bg-destructive",
    );
  });

  it("disables interaction when disabled", () => {
    render(<Button disabled>Unavailable</Button>);
    expect(screen.getByRole("button", { name: "Unavailable" })).toBeDisabled();
  });

  it("renders its child element when asChild is used", () => {
    render(
      <Button asChild>
        <a href="/somewhere">Wrapped link</a>
      </Button>,
    );
    const link = screen.getByRole("link", { name: "Wrapped link" });
    expect(link).toHaveClass("bg-primary");
    expect(link).not.toHaveAttribute("type");
  });
});
