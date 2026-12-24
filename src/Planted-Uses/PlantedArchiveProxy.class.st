"
I stand for a `PlantedArchive`, and I lack the message that `PlantedVault` sends after the planted change.

```smalltalk
PlantedVault new keep: PlantedArchiveProxy new
```
"
Class {
	#name : 'PlantedArchiveProxy',
	#superclass : 'Object',
	#category : 'Planted-Uses',
	#package : 'Planted-Uses'
}

{ #category : 'printing' }
PlantedArchiveProxy >> archiveFooter [

	^ 'no archiveFooter'
]

{ #category : 'adding' }
PlantedArchiveProxy >> goIntoAVault [

	^ PlantedVault new keep: self
]

{ #category : 'printing' }
PlantedArchiveProxy >> printed [

	^ 'stands for an archive'
]

{ #category : 'initialization' }
PlantedArchiveProxy >> restore [

	^ self
]

{ #category : 'accessing' }
PlantedArchiveProxy >> youngest [

	^ 'a proxy'
]
