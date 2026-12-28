import "./luma-spin.css";

// Adapted from Luma Spin by @theritikk, https://21st.dev/@theritikk/components/luma-spin
export function LumaSpin() {
  return (
    <div aria-hidden="true" className="luma-spin relative aspect-square w-[65px]">
      <span />
      <span />
    </div>
  );
}

export { LumaSpin as Component };
