import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import Navbar from "./Navbar.jsx";

describe("Navbar", () => {
  it("renders primary public navigation", () => {
    render(
      <MemoryRouter>
        <Navbar />
      </MemoryRouter>,
    );

    expect(screen.getAllByText("Public Map").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Report Issue").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Track Status").length).toBeGreaterThan(0);
  });
});
