import React from "react";
import AvailableSvg from "../../../assets/Available.svg";
import InServiceSvg from "../../../assets/InService.svg";
import ReprocessingneededSvg from "../../../assets/Reprocessingneeded.svg";

const StatusImage = ({ statusNo }) => {
  const statusToImageMap = {
    1: AvailableSvg,
    7: ReprocessingneededSvg,
    8: InServiceSvg,
  };
  const imageSrc = statusToImageMap[statusNo];

  return (
    <div className="w-[136px] mt-1.5">
      <img src={imageSrc} alt="Status Icon" className="w-[112px]" />
    </div>
  );
};

export default StatusImage;
