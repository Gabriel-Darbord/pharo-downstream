"
My package is for Pharo 9, so that a use in it is no news for a later version. The tool must say nothing about me.

```smalltalk
PlantedOldReader new oldest
```
"
Class {
	#name : 'PlantedOldReader',
	#superclass : 'Object',
	#category : 'Planted-SilentUses-Pharo9',
	#package : 'Planted-SilentUses-Pharo9'
}

{ #category : 'accessing' }
PlantedOldReader >> oldest [

	^ PlantedArchive new oldest
]
