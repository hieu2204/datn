import { Phone } from "lucide-react";
import { EMERGENCY_CALLS, telHref } from "@/lib/site";
import { Button, type ButtonProps } from "@/components/ui/button";

/** Mỗi số cấp cứu một nút gọi; số đầu nổi bật nhất. */
export function EmergencyCallButtons({ calls = EMERGENCY_CALLS, size }: { calls?: readonly string[]; size?: ButtonProps["size"] }) {
  return calls.map((number, index) => (
    <Button key={number} size={size} variant={index === 0 ? "danger" : "danger-outline"} asChild>
      <a href={telHref(number)}>
        <Phone aria-hidden />
        Gọi {number}
      </a>
    </Button>
  ));
}
