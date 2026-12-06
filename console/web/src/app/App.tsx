import { RouterProvider } from "@tanstack/react-router";
import { Providers, makeQueryClient } from "./providers";
import { router } from "./router";

const client = makeQueryClient();

export function App() {
  return (
    <Providers client={client}>
      <RouterProvider router={router} />
    </Providers>
  );
}
