import type { Metadata } from "next";
import { redirect } from "next/navigation";

export const metadata: Metadata = {
  title: "对话",
};

/** 检测入口已收敛到对话内，旧地址直接回到对话页。 */
export default function DetectPage() {
  redirect("/user/chat");
}
