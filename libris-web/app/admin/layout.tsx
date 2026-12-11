// import { Dasboard } from "@/components/admin/Dasboard";
import { Dasboard } from "@/components/admin/Dasboard";
import UserArea from "@/components/user/UserArea";
import { SidebarProvider } from "@/context/SidebarContext";

export const instant = false;

export default function AdminLayout({
  children,
}: LayoutProps<"/admin">) {

  return (
    <SidebarProvider>
      <Dasboard userArea={<UserArea />}>
        {children}
      </Dasboard>
    </SidebarProvider>
  );
}
