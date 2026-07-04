import StatusImage from "./StatusImage";


const formatTime = (totalSeconds) => {
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);

  return `${hours.toString().padStart(2, "0")}:${minutes
    .toString()
    .padStart(2, "0")}`;
};


const formatDuration = (stringTime) => {
  const seconds = Number(stringTime);
  const days = Math.floor(seconds / (3600 * 24));
  const hours = Math.floor((seconds % (3600 * 24)) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);

  return `${days}d ${hours.toString().padStart(2, "0")}h ${minutes
    .toString()
    .padStart(2, "0")}min`;
};


const StatusIndicator = ({ status }) => {
  const getIndicator = () => {
    const specialCases = [1, 7, 8];
    if (specialCases.includes(status.no)) {
      return <StatusImage statusNo={status.no} />;
    }
    const indicators = [
      { no: 2, highlightIndex: 1, highlightColor: "bg-ring-200" },
      { no: 3, highlightIndex: 0, highlightColor: "bg-ring-100" },
      { no: 4, highlightIndex: 1, highlightColor: "bg-ring-200" },
      { no: 5, highlightIndex: 2, highlightColor: "bg-ring-300" },
      { no: 6, highlightIndex: 3, highlightColor: "bg-ring-400" },
      { no: 9, highlightIndex: 2, highlightColor: "bg-ring-300" },
      { no: 10, highlightIndex: 1, highlightColor: "bg-ring-200" },
      { no: 11, highlightIndex: 2, highlightColor: "bg-ring-300" },
    ];

    const currentIndicator = indicators.find(
      (indicator) => indicator.no === status.no
    );
    if (currentIndicator) {
      const { highlightIndex, highlightColor } = currentIndicator;

      return (
        <div className="w-[136px] flex">
          {[...Array(4)].map((_, index) => (
            <div
              key={index}
              className={`rounded-full mt-3 h-6 w-6 mx-[3px] ${
                index === highlightIndex ? highlightColor : "bg-sanaGray-800"
              } flex flex-row justify-center items-center`}
            >
              {index === highlightIndex && (
                <div className="h-3 w-3 bg-sanaGray-900 rounded-full" />
              )}
            </div>
          ))}
        </div>
      );
    }

    return null;
  };

  const getStatusMsg = () => {
    const statusMessages = {
      1: {
        text: status.msg,
        color: "text-available",
      },
      2: {
        text: status.msg,
        color: "text-red-500",
      },
      4: {
        text: status.msg,
        color: "text-sanaGray-100",
      },
      5: {
        text: `${status.msg}: (${formatTime(status.remaining_seconds)})`,
        marginTop: "mt-2",
      },
      6: {
        text: `${status.msg}: (${formatTime(status.remaining_seconds)})`,
        marginTop: "mt-2",
      },
      7: {
        text: status.msg,
        color: "text-reprocessingNeeded",
      },
      8: {
        text: status.msg,
        color: "text-sanaGray-100",
        marginTop: "mt-2",
      },
      9: {
        text: `${status.msg}: (${formatTime(status.remaining_seconds)})`,
        marginTop: "mt-2",
      },
      11: {
        text: status.msg,
        color: status.wait_for_release_overdue ? "text-red-500" : "text-sanaGray-100",
        marginTop: "mt-2",
      },
    };

    const formatSubMsg = `${status.submsg} ${formatDuration(status.elapsed_seconds)}`;

    // TODO: vertically center text, not by manual mt-2

    const currentStatus = statusMessages[status.no];
    return (currentStatus ? (
      <div className="flex flex-col justify-center items-start">
        <div className={`p-0 m-0 ${currentStatus.color} ${currentStatus.marginTop}`} >
          {currentStatus.text}
        </div>
        {status.submsg && (
          <div className="text-xs p-0 mx-0 -my-1 text-sanaGray-600">
            {formatSubMsg}
          </div>
        )}
      </div>
    ) : (
      <div className="mt-2">{status.msg}</div>
    ));
  };


  // TODO: get rid of tracking-tighter
  return (
      <div className="flex">
        {getIndicator()}
        {getStatusMsg()}
      </div>
  );
};

export default StatusIndicator;
