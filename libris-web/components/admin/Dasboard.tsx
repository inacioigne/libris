"use client";
import { ReactNode } from "react";
import { AppHeader } from "./AppHeader";
import { useSidebar } from "@/context/SidebarContext";
import { AppSidebar } from "./AppSidebar";

type DashboardProps = {
  children: ReactNode;
  userArea: ReactNode;
};

export function Dasboard(
  {
    children,
    userArea,
  }: DashboardProps
) {
  const { isExpanded, isHovered, isMobileOpen } = useSidebar();
  const mainContentMargin = isMobileOpen
    ? "ml-0"
    : isExpanded || isHovered
      ? "lg:ml-[290px]"
      : "lg:ml-[90px]";

  return (
    <div className="min-h-screen xl:flex">
      <AppSidebar  />
      <div
        className={`flex-1 transition-all  duration-300 ease-in-out ${mainContentMargin}`}
      >
        <AppHeader userArea={userArea} />
        {children}
      </div>
    </div>
  );
}
