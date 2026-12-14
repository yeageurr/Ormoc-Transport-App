import axiosClient from "./axiosClient";

export const getDashboardTrips = async () => {
  const response = await axiosClient.get("/admin/dashboard-trips");
  return response.data;
};
