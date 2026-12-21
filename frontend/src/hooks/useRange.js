import { useState } from "react";

import { daysAgo, today } from "@/lib/utils";


export function useRange(days = 29) {
  return useState({
    date_from: daysAgo(days),
    date_to: today(),
  });
}