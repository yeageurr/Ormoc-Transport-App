import axiosClient from "./axiosClient";

export const getDashboardTrips = async () => {
  const response = await axiosClient.get("/admin/dashboard-trips");
  return response.data;
};

export const getDashboardTripDetail = async (tripId) => {
  const response = await axiosClient.get(`/admin/dashboard-trips/${tripId}`);
  return response.data;
};
