import { useContext } from "react";
import { MeetingContext } from "./MeetingContextStore";

export function useMeetings() {
  const context = useContext(MeetingContext);
  if (!context) throw new Error("useMeetings must be used within MeetingProvider");
  return context;
}
