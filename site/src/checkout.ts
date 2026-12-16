export function total(order: number, fixed: boolean) {
  return order + ((fixed ? order >= 75 : order > 75) ? 0 : 5);
}
