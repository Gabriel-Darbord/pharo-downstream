"
I stand for a `PlantedArchive`, and I know the message that `PlantedVault` sends after the planted change. The tool must say nothing about me.

```smalltalk
PlantedVault new keep: PlantedReadyArchiveProxy new
```
"
Class {
	#name : 'PlantedReadyArchiveProxy',
	#superclass : 'Object',
	#category : 'Planted-SilentUses',
	#package : 'Planted-SilentUses'
}

{ #category : 'printing' }
PlantedReadyArchiveProxy >> archiveFooter [

	^ 'no archiveFooter'
]

{ #category : 'adding' }
PlantedReadyArchiveProxy >> goIntoAVault [

	^ PlantedVault new keep: self
]

{ #category : 'initialization' }
PlantedReadyArchiveProxy >> prepareArchive [

	^ self
]

{ #category : 'printing' }
PlantedReadyArchiveProxy >> printed [

	^ 'stands for an archive'
]

{ #category : 'initialization' }
PlantedReadyArchiveProxy >> restore [

	^ self
]
