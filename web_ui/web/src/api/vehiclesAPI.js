import axiosClient from "./axiosClient";

export const getVehicles = async () => {
  const response = await axiosClient.get("/vehicles");
  return response.data;
};
