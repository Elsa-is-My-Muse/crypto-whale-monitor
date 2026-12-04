/** Fixed at build time. A URL parameter can never enable demo in production. */
export const isDemo = import.meta.env.VITE_DEMO_MODE === "true";
export const logoUrl = `${import.meta.env.BASE_URL}whale.svg`;
