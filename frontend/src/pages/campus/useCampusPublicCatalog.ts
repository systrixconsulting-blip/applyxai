import { useQuery } from "@tanstack/react-query";
import { institute } from "../../services/endpoints";
import type { CampusCatalog } from "../../lib/campusSiteHelpers";

const EMPTY: CampusCatalog = { courses: [], trainers: [], blog: [], gallery: [] };

export function useCampusPublicCatalog(enabled = true) {
  return useQuery({
    queryKey: ["site", "campus-os", "catalog"],
    enabled,
    staleTime: 60_000,
    queryFn: async (): Promise<CampusCatalog> => {
      const [courses, trainers, blog, gallery] = await Promise.all([
        institute.siteCampusOs.courses(),
        institute.siteCampusOs.trainers(),
        institute.siteCampusOs.blog(),
        institute.siteCampusOs.gallery(),
      ]);
      return {
        courses: courses.items ?? [],
        trainers: trainers.items ?? [],
        blog: blog.items ?? [],
        gallery: gallery.items ?? [],
      };
    },
  });
}

export function catalogOrEmpty(data: CampusCatalog | undefined): CampusCatalog {
  return data ?? EMPTY;
}