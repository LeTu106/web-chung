"use client";
import { useEffect, useState } from "react";
import { blankPost, PostEditor } from "@/components/PostEditor";
import { Shell } from "@/components/Shell";
import type { PostInput } from "@/lib/types";

export default function NewPostPage() {
  // Ngày giờ lấy lúc mở trang, không lấy lúc đóng gói web
  const [initial, setInitial] = useState<PostInput | null>(null);
  useEffect(() => setInitial(blankPost("market")), []);
  return <Shell><div className="scroll"><div className="column">{initial && <PostEditor id={null} initial={initial} version="moi" />}</div></div></Shell>;
}
